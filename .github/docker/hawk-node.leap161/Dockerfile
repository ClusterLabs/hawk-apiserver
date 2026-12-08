FROM docker.io/opensuse/leap:16.1

# Build and runtime dependencies for the standalone Go server and cluster tests.
# The Leap 16.1 image can be ahead of its repositories; allow dependency downgrades.
RUN zypper -n refresh \
 && zypper -n install --no-recommends --allow-downgrade \
      systemd openssh-server iproute2 \
      make gcc go pam-devel pacemaker-devel libqb-devel libxml2-devel git \
      pacemaker corosync crmsh resource-agents drbd-utils libdlm lvm2 mdadm \
      fence-agents-virsh fence-agents-vmware-rest fence-agents-sbd \
      openssl sudo sbd graphviz mailx nfs-kernel-server apache2 haproxy nginx \
 && zypper -n clean -a

# allow root password login (specifically for the tests)
RUN sed -i \
      -e 's/^#\?PermitRootLogin .*/PermitRootLogin yes/' \
      -e 's/^#\?PasswordAuthentication .*/PasswordAuthentication yes/' \
      /usr/etc/ssh/sshd_config

RUN ssh-keygen -t rsa -N "" -f /root/.ssh/id_rsa \
 && cat /root/.ssh/id_rsa.pub >> /root/.ssh/authorized_keys

# unlock root and set password to "linux"
RUN passwd -u root || true && echo -e "linux\nlinux" | passwd root

# start sshd under systemd (`crm cluster init` will start it later anyway)
RUN systemctl enable sshd

CMD ["/usr/lib/systemd/systemd", "--system"]
