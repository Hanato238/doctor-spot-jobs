def main() -> None:
    """pyproject の `spotjobs` コマンドの入口。"""
    import sys

    from spotjobs.cli import main as cli_main

    sys.exit(cli_main())
