import os
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
load_dotenv(REPO_ROOT / ".env")


def run_replay_mode(env: dict[str, str]) -> int:
    """Run deterministic replay mode via replay_runner.py."""
    cmd = [sys.executable, str(BASE_DIR / "replay_runner.py")]
    proc = subprocess.run(cmd, env=env)
    return proc.returncode


def run_live_mode(env: dict[str, str]) -> int:
    """Run price_producer.py and news_producer.py together in LIVE mode."""
    price_proc = subprocess.Popen(
        [sys.executable, str(BASE_DIR / "price_producer.py")], env=env
    )
    news_proc = subprocess.Popen(
        [sys.executable, str(BASE_DIR / "news_producer.py")], env=env
    )

    try:
        while True:
            p_code = price_proc.poll()
            n_code = news_proc.poll()

            if p_code is not None and n_code is not None:
                return 0 if (p_code == 0 and n_code == 0) else (p_code or n_code)

            if p_code is not None and p_code != 0:
                news_proc.terminate()
                return p_code

            if n_code is not None and n_code != 0:
                price_proc.terminate()
                return n_code

            time.sleep(0.5)
    except KeyboardInterrupt:
        price_proc.terminate()
        news_proc.terminate()
        price_proc.wait(timeout=10)
        news_proc.wait(timeout=10)
        return 0


def main() -> None:
    env = os.environ.copy()
    env.setdefault(
        "KAFKA_BOOTSTRAP_SERVERS", env.get("KAFKA_HOST_BOOTSTRAP", "localhost:29092")
    )
    mode = env.get("MODE", "REPLAY").strip().upper()

    if mode == "REPLAY":
        sys.exit(run_replay_mode(env))
    if mode == "LIVE":
        sys.exit(run_live_mode(env))

    print(f"Unsupported MODE='{mode}'. Use MODE=REPLAY or MODE=LIVE.")
    sys.exit(1)


if __name__ == "__main__":
    main()
