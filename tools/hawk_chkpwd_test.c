#define _GNU_SOURCE
/* Exercise the helper's input and conversation code without setuid or PAM login. */
#include <assert.h>
#include <sys/wait.h>
#define main helper_main
#include "hawk_chkpwd.c"
#undef main

static void password_case(const char *input, size_t length, int expected)
{
	int pipefd[2];
	assert(pipe(pipefd) == 0);
	pid_t child = fork();
	assert(child >= 0);
	if (child == 0) {
		close(pipefd[0]);
		/* Separate writes exercise short reads; stdin's delimiter remains EOF. */
		for (size_t i = 0; i < length; ++i)
			if (write(pipefd[1], input + i, 1) != 1)
				break;
		close(pipefd[1]);
		_exit(0);
	}
	close(pipefd[1]);
	assert(dup2(pipefd[0], STDIN_FILENO) == STDIN_FILENO);
	close(pipefd[0]);
	struct credentials credentials = {0};
	assert(read_password(&credentials) == expected);
	if (expected) {
		assert(strlen(credentials.password) == length);
		assert(memcmp(credentials.password, input, length) == 0);
	}
	explicit_bzero(&credentials, sizeof(credentials));
	int status;
	assert(waitpid(child, &status, 0) == child);
	assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
}

int main(void)
{
	assert(valid_username("alice@example.org"));
	assert(valid_username("DOMAIN\\alice"));
	assert(!valid_username(""));
	assert(!valid_username("alice\nforged log"));
	assert(!valid_username("alice\033[31m"));
	char long_user[USERNAME_MAX + 2];
	memset(long_user, 'a', sizeof(long_user));
	long_user[sizeof(long_user) - 1] = '\0';
	assert(!valid_username(long_user));

	char password[PASSWORD_MAX + 1];
	memset(password, 'x', sizeof(password));
	password_case("", 0, 0);
	password_case("a\0b", 3, 0);
	password_case("long\npassword", 13, 1);
	password_case(password, PASSWORD_MAX, 1);
	password_case(password, PASSWORD_MAX + 1, 0);

	struct credentials credentials = {.password = "secret"};
	struct pam_message prompt = {.msg_style = PAM_PROMPT_ECHO_OFF};
	struct pam_message info = {.msg_style = PAM_TEXT_INFO};
	const struct pam_message *messages[] = {&info, &prompt};
	struct pam_response *reply = NULL;
	assert(converse(2, messages, &reply, &credentials) == PAM_SUCCESS);
	assert(reply[0].resp == NULL);
	assert(strcmp(reply[1].resp, "secret") == 0);
	explicit_bzero(reply[1].resp, strlen(reply[1].resp));
	free(reply[1].resp);
	free(reply);
	/* An unsupported prompt after an allocated response must free that response. */
	info.msg_style = PAM_PROMPT_ECHO_ON;
	messages[0] = &prompt;
	messages[1] = &info;
	assert(converse(2, messages, &reply, &credentials) == PAM_CONV_ERR);
	assert(reply == NULL);
	assert(converse(0, messages, &reply, &credentials) == PAM_CONV_ERR);
	messages[0] = NULL;
	assert(converse(1, messages, &reply, &credentials) == PAM_CONV_ERR);
	explicit_bzero(&credentials, sizeof(credentials));
	return 0;
}
