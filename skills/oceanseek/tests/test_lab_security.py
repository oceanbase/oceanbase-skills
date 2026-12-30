"""Offline checks for credential failures and command-scoped OBD settings."""
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run_shell(body, home, **settings):
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-c", body, "test", "--dedicated-host", "192.0.2.10"],
        cwd=str(home), env=dict(settings, HOME=str(home), PATH="/usr/bin:/bin"),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
    )


class MinioCredentials(unittest.TestCase):
    def generate(self, script, command, home):
        # Run the actual credential block, excluding download and service startup.
        source = (SCRIPTS / script).read_text()
        block = source.split("tar -xf layer usr/bin/minio usr/bin/mc\n"
                             if script == "lab-vault.sh" else "tar xf minio.tar usr/bin/minio usr/bin/mc\n", 1)[1]
        block = block.split("nohup ", 1)[0]
        self.assertIn("set -euo pipefail", source)
        return run_shell("""set -euo pipefail
umask 077
openssl() {
    if [[ $3 == "$FAIL_SIZE" ]]; then
        case "$MODE" in
            error) printf '%0*d' "$(($3 * 2))" 0; return 3 ;;
            empty) return 0 ;;
            short) echo a ;;
            invalid) printf '%*s' "$(($3 * 2))" z ;;
        esac
    fi
    printf '%0*d' "$(($3 * 2))" 0
}
""" + block + """
printf '%s %s' "${#MINIO_ROOT_USER}" "${#MINIO_ROOT_PASSWORD}"
""", home, FAIL_SIZE=str(command[0]), MODE=command[1])

    def test_generation_failure_stops_before_writing_or_starting(self):
        for script, sizes in (("lab-vault.sh", (12, 22)), ("ocp_lab/minio.sh", (10, 20))):
            for size in sizes:
                for mode in ("error", "empty", "short", "invalid"):
                    with self.subTest(script=script, size=size, mode=mode), tempfile.TemporaryDirectory() as tmp:
                        result = self.generate(script, (size, mode), tmp)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual(result.stdout, b"")
                        self.assertFalse((Path(tmp) / "minio.env").exists())

    def test_valid_credentials(self):
        for script, lengths in (("lab-vault.sh", b"24 44"), ("ocp_lab/minio.sh", b"20 40")):
            with self.subTest(script=script), tempfile.TemporaryDirectory() as tmp:
                result = self.generate(script, (0, "ok"), tmp)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, lengths)
                if script == "ocp_lab/minio.sh":
                    env = Path(tmp) / "minio.env"
                    self.assertEqual(env.stat().st_mode & 0o777, 0o600)
                    self.assertEqual(env.read_text(), "MINIO_ROOT_USER=" + "0"*20 +
                                     "\nMINIO_ROOT_PASSWORD=" + "0"*40 + "\n")


class ObdSettings(unittest.TestCase):
    def test_restore_on_success_failure_and_signal(self):
        source = (SCRIPTS / "ocp_lab/obd.sh").read_text()
        self.assertNotIn("obd env set", source)
        # Substitute only the platform-specific preamble and start helper.
        commands = source.split("source /etc/profile.d/obd.sh\n", 1)[1]
        commands = commands.replace("py=/usr/libexec/platform-python", "py=platform_python")
        for phase in ("success", "disable", "clone", "deploy", "start", "signal"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp) / ".obd/mirror/remote"
                repo.mkdir(parents=True)
                original = "[one]\nenabled=1\n[two]\nenabled=0\n"
                (repo / "mixed.repo").write_text(original)
                result = run_shell("""set -eo pipefail
private_root() { return 0; }
platform_python() {
    if [[ $1 == */redact.py ]]; then cat; return; fi
    [[ $1 == */hook.py && -z ${IO_DEFAULT_CONFIRM:-} ]] || exit 93
    echo start >>trace
    [[ $PHASE != start ]]
}
obd() {
    [[ $OBD_HOME == "$HOME" ]] || exit 91
    echo "$2:${IO_DEFAULT_CONFIRM:-off}" >>trace
    case "$1 $2" in
        'mirror list') return 0 ;;
        'mirror disable') echo disabled >"$HOME/.obd/mirror/remote/mixed.repo" ;;
        'mirror clone'|'cluster deploy') grep -qx disabled "$HOME/.obd/mirror/remote/mixed.repo" ;;
        *) exit 92 ;;
    esac
    if [[ $PHASE == signal ]]; then kill -TERM "$$"; fi
    [[ $PHASE != "$2" ]]
}
""" + commands, tmp, PHASE=phase, OBD_HOME="/unexpected", IO_DEFAULT_CONFIRM="1")
                self.assertEqual(result.returncode, {"success": 0, "signal": 143}.get(phase, 1),
                                 result.stderr)
                self.assertEqual((repo / "mixed.repo").read_text(), original)
                self.assertFalse(list((Path(tmp) / ".obd").glob(".ocp-mirrors.*")))
                trace = (Path(tmp) / "trace").read_text().splitlines()
                self.assertEqual(trace[:2], ["list:off", "disable:off"])
                if phase == "success":
                    self.assertEqual(trace[2:], ["clone:off"] * 5 + ["deploy:1", "start"])


if __name__ == "__main__":
    unittest.main()
