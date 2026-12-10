"""Run the CMD application with python -m src.main."""


def main(argv=None):
    from .cli import main as console_main
    return console_main(argv)


if __name__ == "__main__":
    main()
