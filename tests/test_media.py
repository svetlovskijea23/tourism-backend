from tests.helpers import API, JPG, PNG


def upload(client, poi_id, account=None, data=PNG, name="photo.png", content_type="image/png"):
    headers = account.headers if account else {}
    return client.post(f"{API}/pois/{poi_id}/media", files={"file": (name, data, content_type)}, headers=headers)


def test_owner_uploads_photo(client, make_user, create_poi):
    user = make_user()
    poi_id = create_poi(user)["id"]
    r = upload(client, poi_id, user)
    assert r.status_code == 201
    url = r.json()["url"]
    assert url.startswith("/static/uploads/") and url.endswith(".png")
    detail = client.get(f"{API}/pois/{poi_id}", headers=user.headers).json()
    assert detail["media"] == [{"url": url}]


def test_jpeg_is_accepted(client, make_user, create_poi):
    user = make_user()
    r = upload(client, create_poi(user)["id"], user, data=JPG, name="photo.jpg", content_type="image/jpeg")
    assert r.status_code == 201 and r.json()["url"].endswith(".jpg")


def test_access_control(client, make_user, create_poi):
    owner, stranger, admin = make_user(), make_user(), make_user("admin")
    poi_id = create_poi(owner)["id"]
    assert upload(client, poi_id).status_code == 401
    assert upload(client, poi_id, stranger).status_code == 403
    assert upload(client, poi_id, admin).status_code == 201


def test_missing_poi_and_invalid_id(client, make_user):
    user = make_user()
    assert upload(client, "0" * 24, user).status_code == 404
    assert upload(client, "abc", user).status_code == 422


def test_rejects_non_images_even_with_image_extension(client, make_user, create_poi):
    user = make_user()
    poi_id = create_poi(user)["id"]
    r = upload(client, poi_id, user, data=b"just some text", name="fake.jpg", content_type="image/jpeg")
    assert r.status_code == 415
    assert upload(client, poi_id, user, data=b"GIF89a....", name="a.gif", content_type="image/gif").status_code == 415


def test_rejects_too_large_file(client, make_user, create_poi):
    user = make_user()
    poi_id = create_poi(user)["id"]
    big = PNG + b"0" * (5 * 1024 * 1024)
    assert upload(client, poi_id, user, data=big).status_code == 413


def test_missing_file_field(client, make_user, create_poi):
    user = make_user()
    r = client.post(f"{API}/pois/{create_poi(user)['id']}/media", headers=user.headers)
    assert r.status_code == 422


def test_photo_limit_per_poi(client, make_user, create_poi):
    user = make_user()
    poi_id = create_poi(user)["id"]
    for _ in range(10):
        assert upload(client, poi_id, user).status_code == 201
    r = upload(client, poi_id, user)
    assert r.status_code == 400
    assert len(client.get(f"{API}/pois/{poi_id}", headers=user.headers).json()["media"]) == 10
