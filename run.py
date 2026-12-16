"""Punto de entrada para el instalador (PyInstaller) y para `python3 run.py`."""
import sys


def probar_llavero(ruta: str) -> None:
    """Autoprueba del instalador: guarda, lee y borra un dato de mentira en el llavero real
    y escribe OK o el error en `ruta` (la app empaquetada no tiene consola)."""
    try:
        import keyring
        keyring.set_password("WA Clinica autoprueba", "x", "valor")
        ok = keyring.get_password("WA Clinica autoprueba", "x") == "valor"
        keyring.delete_password("WA Clinica autoprueba", "x")
        resultado = "OK " + type(keyring.get_keyring()).__name__ if ok else "FALLO: no devolvió el valor"
    except Exception as exc:  # noqa: BLE001
        resultado = f"FALLO: {type(exc).__name__}: {exc}"
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(resultado)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--probar-llavero":
        probar_llavero(sys.argv[2])
    else:
        from wa_clinica.gui import main
        main()
