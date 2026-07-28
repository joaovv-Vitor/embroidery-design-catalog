from getpass import getpass

from pwdlib import PasswordHash


def main() -> None:
    password = getpass("Senha administrativa: ")
    confirmation = getpass("Confirme a senha: ")
    if password != confirmation:
        raise SystemExit("As senhas informadas não são iguais.")
    if len(password) < 12:
        raise SystemExit("A senha deve possuir pelo menos 12 caracteres.")

    print(PasswordHash.recommended().hash(password))


if __name__ == "__main__":
    main()
