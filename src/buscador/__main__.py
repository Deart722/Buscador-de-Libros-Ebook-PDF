"""Arranque: `python -m buscador`."""
import uvicorn

from .app import crear_app
from .config import cargar_config


def main() -> None:
    config = cargar_config()
    print(f"Buscador de libros en http://127.0.0.1:{config.puerto}  (Ctrl+C para salir)")
    uvicorn.run(crear_app(config), host="127.0.0.1", port=config.puerto)


if __name__ == "__main__":
    main()
