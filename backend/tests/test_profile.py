from tests.contract import ContractClient


def test_profile_gives_owner_name_and_time_zone(client: ContractClient) -> None:
    response = client.get("/api/profile")

    assert response.status_code == 200
    assert response.json() == {"name": "Дмитрий", "timeZone": "Europe/Moscow"}
