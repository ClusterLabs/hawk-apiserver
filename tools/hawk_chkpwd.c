/*
 * Privileged PAM password checker for hawk-apiserver.
 * Derived from the Hawk helper by Tim Serong and SUSE's unix2_chkpwd.
 * Copyright (C) 2002 SUSE LLC. See COPYING for license terms.
 *
 * Install root:haclient, mode 4750. The web server remains unprivileged.
 * Contract: one username argument, password bytes on stdin terminated by EOF,
 * exit 0 only when authentication AND account validation succeed. Never print
 * credentials or accept a caller-selected PAM policy.
 */
#define _GNU_SOURCE
#include <security/pam_appl.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <pwd.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <syslog.h>
#include <unistd.h>

#define HAWK_PAM_SERVICE "hawk-apiserver"
#define PASSWORD_MAX 4096
#define USERNAME_MAX 1024

struct credentials {
	char password[PASSWORD_MAX + 1];
};

/* Reject control bytes before NSS, PAM or logging sees the username. Do not
 * impose a local Unix-only character whitelist on directory-service accounts.
 * This limit is a protocol bound, not a truncated account lookup.
 */
static int valid_username(const char *user)
{
	size_t length = strnlen(user, USERNAME_MAX + 1);
	if (length == 0 || length > USERNAME_MAX)
		return 0;
	for (size_t i = 0; i < length; ++i) {
		unsigned char c = (unsigned char)user[i];
		if (c < 0x20 || c == 0x7f)
			return 0;
	}
	return 1;
}

/* NSS supplies both local and directory-backed supplementary groups. Copy the
 * primary gid before another NSS lookup can invalidate getpwnam's storage.
 */
static int in_haclient(const char *user)
{
	struct passwd *pw = getpwnam(user);
	if (!pw)
		return 0;
	gid_t primary = pw->pw_gid;
	struct group *group = getgrnam("haclient");
	if (!group)
		return 0;
	gid_t required = group->gr_gid;
	int count = 0, allowed = 0;
	getgrouplist(user, primary, NULL, &count);
	if (count <= 0 || count > 65536)
		return 0;
	gid_t *groups = calloc((size_t)count, sizeof(*groups));
	if (!groups)
		return 0;
	if (getgrouplist(user, primary, groups, &count) >= 0) {
		for (int i = 0; i < count; ++i)
			if (groups[i] == required)
				allowed = 1;
	}
	free(groups);
	return allowed;
}

/* EOF is the only delimiter: a newline can be part of a password. Read one
 * extra byte to detect overflow; reject embedded NUL rather than authenticating
 * a silently truncated password. Short reads and interrupted reads are normal.
 */
static int read_password(struct credentials *credentials)
{
	size_t used = 0;
	for (;;) {
		ssize_t n = read(STDIN_FILENO, credentials->password + used,
				sizeof(credentials->password) - used);
		if (n < 0) {
			if (errno == EINTR)
				continue;
			return 0;
		}
		if (n == 0)
			break;
		if (memchr(credentials->password + used, '\0', (size_t)n))
			return 0;
		used += (size_t)n;
		if (used > PASSWORD_MAX)
			return 0;
	}
	credentials->password[used] = '\0';
	return used != 0;
}

/* PAM owns successful responses. On failure, this callback owns and clears
 * every partially allocated response. Interactive/MFA prompts are unsupported:
 * this interface carries exactly one password, never a username response.
 */
static int converse(int count, const struct pam_message **messages,
		struct pam_response **responses, void *data)
{
	const struct credentials *credentials = data;
	if (count <= 0 || count > PAM_MAX_NUM_MSG || !messages || !responses)
		return PAM_CONV_ERR;
	*responses = NULL;
	struct pam_response *reply = calloc((size_t)count, sizeof(*reply));
	if (!reply)
		return PAM_BUF_ERR;
	int status = PAM_CONV_ERR;
	for (int i = 0; i < count; ++i) {
		if (!messages[i])
			goto fail;
		switch (messages[i]->msg_style) {
		case PAM_PROMPT_ECHO_OFF:
			reply[i].resp = strdup(credentials->password);
			if (!reply[i].resp) {
				status = PAM_BUF_ERR;
				goto fail;
			}
			break;
		case PAM_TEXT_INFO:
		case PAM_ERROR_MSG:
			break;
		default:
			goto fail;
		}
	}
	*responses = reply;
	return PAM_SUCCESS;
fail:
	for (int i = 0; i < count; ++i) {
		if (reply[i].resp) {
			explicit_bzero(reply[i].resp, strlen(reply[i].resp));
			free(reply[i].resp);
		}
	}
	free(reply);
	return status;
}

int main(int argc, char **argv)
{
	struct credentials credentials = {0};
	pam_handle_t *pam = NULL;
	int result = EXIT_FAILURE;
	struct rlimit no_core = {0, 0};

	/* Do not inherit filesystem context, secrets in environment variables, or
	 * extra descriptors from a caller of this setuid program. Keep stdin for
	 * the password pipe, and ensure the standard descriptors are valid.
	 */
	umask(077);
	if (setrlimit(RLIMIT_CORE, &no_core) != 0 || chdir("/") != 0 ||
	    clearenv() != 0 || setenv("PATH", "/usr/sbin:/usr/bin:/sbin:/bin", 1) != 0)
		return EXIT_FAILURE;
	int fd;
	while ((fd = open("/dev/null", O_RDWR)) >= 0 && fd <= STDERR_FILENO)
		;
	if (fd < 0)
		return EXIT_FAILURE;
	close(fd);
	if (close_range(3, ~0U, 0) != 0)
		return EXIT_FAILURE;

	/* Bound the entire invocation, including a caller that never closes stdin.
	 * Use default signal behavior, not unsafe user-space crash handlers.
	 */
	sigset_t mask;
	sigemptyset(&mask);
	if (sigprocmask(SIG_SETMASK, &mask, NULL) != 0 ||
	    signal(SIGALRM, SIG_DFL) == SIG_ERR)
		return EXIT_FAILURE;
	alarm(30);
	openlog("hawk-apiserver_chkpwd", LOG_PID, LOG_AUTHPRIV);
	if (argc != 2 || !valid_username(argv[1])) {
		syslog(LOG_NOTICE, "Invalid authentication request");
		goto out;
	}
	if (isatty(STDIN_FILENO) || !in_haclient(argv[1]) || !read_password(&credentials)) {
		syslog(LOG_NOTICE, "Authentication input or group check failed");
		goto out;
	}
	struct pam_conv conversation = {converse, &credentials};
	int status = pam_start(HAWK_PAM_SERVICE, argv[1], &conversation, &pam);
	if (status == PAM_SUCCESS)
		status = pam_authenticate(pam, PAM_DISALLOW_NULL_AUTHTOK);
	/* Web login cannot renew an expired password. Fail closed for all account
	 * errors, including PAM_NEW_AUTHTOK_REQD and PAM_ACCT_EXPIRED.
	 */
	if (status == PAM_SUCCESS)
		status = pam_acct_mgmt(pam, PAM_DISALLOW_NULL_AUTHTOK);
	if (pam) {
		int end_status = pam_end(pam, status);
		if (end_status != PAM_SUCCESS)
			status = end_status;
	}
	if (status == PAM_SUCCESS)
		result = EXIT_SUCCESS;
	else
		syslog(LOG_NOTICE, "PAM authentication or account validation failed (%d)", status);
out:
	explicit_bzero(&credentials, sizeof(credentials));
	closelog();
	return result;
}
