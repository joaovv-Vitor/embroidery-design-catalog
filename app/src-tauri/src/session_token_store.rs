const KEYRING_SERVICE: &str = "br.com.joojserver.catalogo-bordados";
const KEYRING_ACCOUNT: &str = "admin-session";
const MIN_TOKEN_LENGTH: usize = 32;
const MAX_TOKEN_LENGTH: usize = 256;

fn validate_token(token: &str) -> Result<(), String> {
    if !(MIN_TOKEN_LENGTH..=MAX_TOKEN_LENGTH).contains(&token.len())
        || !token
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'_'))
    {
        return Err("O token de sessão recebido é inválido.".to_string());
    }
    Ok(())
}

fn keyring_entry() -> Result<keyring::Entry, String> {
    keyring::Entry::new(KEYRING_SERVICE, KEYRING_ACCOUNT)
        .map_err(|_| "O cofre seguro deste dispositivo não está disponível.".to_string())
}

fn save_token(token: &str) -> Result<(), String> {
    validate_token(token)?;
    keyring_entry()?
        .set_password(token)
        .map_err(|_| "Não foi possível salvar a sessão no cofre seguro.".to_string())
}

fn load_token() -> Result<Option<String>, String> {
    match keyring_entry()?.get_password() {
        Ok(token) => {
            validate_token(&token)?;
            Ok(Some(token))
        }
        Err(keyring::Error::NoEntry) => Ok(None),
        Err(_) => Err("Não foi possível ler a sessão do cofre seguro.".to_string()),
    }
}

fn clear_token() -> Result<(), String> {
    match keyring_entry()?.delete_credential() {
        Ok(()) | Err(keyring::Error::NoEntry) => Ok(()),
        Err(_) => Err("Não foi possível remover a sessão do cofre seguro.".to_string()),
    }
}

#[tauri::command]
pub async fn save_admin_session_token(token: String) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || save_token(&token))
        .await
        .map_err(|_| "Não foi possível acessar o cofre seguro.".to_string())?
}

#[tauri::command]
pub async fn load_admin_session_token() -> Result<Option<String>, String> {
    tauri::async_runtime::spawn_blocking(load_token)
        .await
        .map_err(|_| "Não foi possível acessar o cofre seguro.".to_string())?
}

#[tauri::command]
pub async fn clear_admin_session_token() -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(clear_token)
        .await
        .map_err(|_| "Não foi possível acessar o cofre seguro.".to_string())?
}

#[cfg(test)]
mod tests {
    use super::validate_token;

    #[test]
    fn accepts_backend_urlsafe_session_tokens() {
        assert!(validate_token("Jdu7nZCgT6XToQ5B_LYqKn4OKWG5xe_qRHuxh0aXT4A").is_ok());
    }

    #[test]
    fn rejects_short_or_unexpected_token_values() {
        assert!(validate_token("short").is_err());
        assert!(validate_token("Jdu7nZCgT6XToQ5B/LYqKn4OKWG5xe+qRHuxh0aXT4A").is_err());
        assert!(validate_token(&"a".repeat(257)).is_err());
    }
}
