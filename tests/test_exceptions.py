from app.core.exceptions import AppException, app_exception_handler


async def test_app_exception_handler_returns_status_and_detail():
    exc = AppException(status_code=418, detail="I'm a teapot")

    response = await app_exception_handler(request=None, exc=exc)

    assert response.status_code == 418
    assert response.body == b'{"error":"I\'m a teapot"}'
