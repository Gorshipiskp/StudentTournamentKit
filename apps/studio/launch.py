"""Local entry point. Open the user's browser only after binding a loopback socket."""

import argparse
import getpass
import os
import socket
import webbrowser

import uvicorn

from .main import HERE, create_app
from .network import certificate, private_ipv4


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument(
        "--browser", action=argparse.BooleanOptionalAction, default=True
    )
    parser.add_argument("--network", action="store_true")
    parser.add_argument("--host", default="")
    args = parser.parse_args()
    host = "127.0.0.1"
    options = {}
    if args.network:
        host = private_ipv4(args.host)
        os.environ["STUDIO_HOSTS"] = host
        os.environ.setdefault("STUDIO_DATA", str(HERE / "data" / "network"))
        if not os.getenv("STUDIO_PASSWORD"):
            os.environ["STUDIO_PASSWORD"] = getpass.getpass(
                "Пароль организатора на этот запуск (от 16 символов) > "
            )
        if len(os.environ["STUDIO_PASSWORD"].strip()) < 16:
            raise SystemExit("Сетевой режим требует пароль от 16 символов.")
        crt, key, digest = certificate(HERE / "data" / "tls", host)
        print("Сертификат для ноутбуков", crt, "SHA256", digest, flush=True)
        options = {"ssl_certfile": crt, "ssl_keyfile": key}
    with socket.socket() as sock:
        try:
            sock.bind((host, args.port))
        except OSError:
            raise SystemExit(f"Порт {args.port} занят. Выберите другой через -Port.")
        sock.listen()
        app = create_app()
        if args.network:
            app.state.cert_digest = digest
        url = ("https" if args.network else "http") + f"://{host}:{args.port}/"
        print("Studio ·", url, flush=True)
        if args.browser:
            webbrowser.open_new_tab(url)
        uvicorn.Server(
            uvicorn.Config(app, access_log=False, proxy_headers=False, **options)
        ).run(sockets=[sock])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
