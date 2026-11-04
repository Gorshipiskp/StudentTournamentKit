from app.infrastructure.control.shutdown_http import control_decision


def test_shutdown_needs_the_local_secret() -> None:
    assert control_decision("POST", "/v1/shutdown", None, "secret") == 403
    assert control_decision("POST", "/v1/shutdown", "nope", "secret") == 403
    assert control_decision("POST", "/v1/shutdown", "secret", "secret") == 200
    assert control_decision("GET", "/v1/health", "secret", "secret") == 404
