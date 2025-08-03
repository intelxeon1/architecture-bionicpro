import datetime
import io
import json
import os
import uuid

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from keycloak import KeycloakOpenID
import uvicorn

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Разрешает все источники 
    allow_credentials=True,
    allow_methods=["*"],  # Разрешает все методы
    allow_headers=["*"],  # Разрешает все заголовки
    expose_headers=["Content-Disposition"]
)

KEYCLOAK_CONFIG = {
    "server_url": os.getenv("KEYCLOAK_SERVER_URL", "http://localhost:8080/"),
    "client_id": os.getenv("KEYCLOAK_CLIENT_ID", "reports-api"),
    "realm_name": os.getenv("KEYCLOAK_REALM_NAME", "reports-realm"),
    "client_secret_key": os.getenv("KEYCLOAK_CLIENT_SECRET"),
}

keycloak_openid = KeycloakOpenID(
    server_url=KEYCLOAK_CONFIG["server_url"],
    client_id=KEYCLOAK_CONFIG["client_id"],
    realm_name=KEYCLOAK_CONFIG["realm_name"],
    client_secret_key=KEYCLOAK_CONFIG["client_secret_key"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# --- ФУНКЦИЯ ДЛЯ ВАЛИДАЦИИ ТОКЕНА ---
async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """
    Декодирует и валидирует JWT токен, полученный от клиента.
    """
    try:
        keycloak_public_key = (
            "-----BEGIN PUBLIC KEY-----\n"
            + keycloak_openid.public_key()
            + "\n-----END PUBLIC KEY-----"
        )

        options = {"verify_aud": True}
        
        decoded_token = jwt.decode(
            token,
            keycloak_public_key,
            algorithms=["RS256"],
            audience=KEYCLOAK_CONFIG["client_id"],
            options=options,
        )
        return decoded_token

    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Невалидный токен: {e}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Произошла ошибка при аутентификации: {e}"
        )

def require_role(required_role: str):
    """
    Эта функция возвращает зависимость, которая проверяет наличие роли у пользователя.
    """
    async def check_role(current_user: dict = Depends(get_current_user)):
        user_roles = current_user.get("realm_access", {}).get("roles", [])

        if required_role not in user_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Недостаточно прав. Требуется роль: '{required_role}'"
            )
        return current_user    
    return check_role


@app.get("/users/me")
async def read_current_user(current_user: dict = Depends(get_current_user)):
    """
    Этот эндпоинт доступен только для аутентифицированных пользователей.
    """
    return {"message": f"Доступ разрешен для клиента 'reports-api'", "user_info": current_user}

@app.get("/reports")
async def get_report(current_user: dict = Depends(require_role("prothetic_user"))):
    """
    Генерирует данные отчета и отдает их как скачиваемый .json файл.
    """
    report_data = str(uuid.uuid4())
    user_name = current_user.get('name', current_user.get('preferred_username', 'unknown_user'))
    content = {
        "report_id": report_data,
        "requested_by": user_name
    }
    json_content = json.dumps(content, indent=2)
    today = datetime.date.today().strftime("%Y-%m-%d")
    file_name = f"report-{user_name}-{today}.json"
    string_io = io.StringIO(json_content)
    headers = {
        f'Content-Disposition': f'attachment; filename="{file_name}"'
    }
    return StreamingResponse(
        content=iter([string_io.read()]),
        media_type="application/json",
        headers=headers
    )

@app.get("/")
def read_root():
    """Открытый эндпоинт, доступный всем."""
    return {"message": "Это публичный эндпоинт."}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
