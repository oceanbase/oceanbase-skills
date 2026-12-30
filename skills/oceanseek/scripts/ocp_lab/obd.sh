set -eo pipefail
# Default ACLs on the data disk can override umask even in a private shell.
root=/data/1/obd-resources/ocpfinal
mkdir -p /data/1/obd-resources
test "$(realpath /data/1/obd-resources)" = /data/1/obd-resources
mkdir -m 700 "$root"
private_root() {
    test -O "$root" && test ! -L "$root" && [[ $(stat -c %a "$root") == *700 ]]
}
private_root
JAVA_HOME=$(dirname "$(dirname "$(rpm -ql java-17-openjdk-headless | grep '/bin/java$' | head -1)")")
export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"
source /etc/profile.d/obd.sh
obd env set IO_DEFAULT_CONFIRM 1
obd mirror disable remote
for rpm in rpm/openjdk-jre*.rpm rpm/ocp-server-ce*.rpm rpm/oceanbase-ce-4*.rpm rpm/oceanbase-ce-utils*.rpm rpm/obproxy-ce*.rpm; do
    obd mirror clone "$rpm"
done
obd cluster deploy ocpfinal -c config.yaml
private_root
