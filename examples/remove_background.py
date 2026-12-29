# Drop-in remove.bg-compatible REST API example (Python)
# Replace api.remove.bg/v1.0/removebg -> iloveaiimg.com/api/v1.0/removebg
import os
import requests

api_key = os.environ["ILOVEAIIMG_API_KEY"]  # sk_... from https://iloveaiimg.com/settings/apikeys

with open("input.jpg", "rb") as f:
    res = requests.post(
        "https://iloveaiimg.com/api/v1.0/removebg",
        headers={"X-Api-Key": api_key},
        files={"image_file": f},
        data={"size": "auto"},
        timeout=60,  # covers 45s synchronous wait
    )
res.raise_for_status()

with open("output.png", "wb") as out:
    out.write(res.content)

print(
    "Saved output.png",
    "credits=", res.headers.get("X-Credits-Charged"),
    "dims=", f"{res.headers.get('X-Width')}x{res.headers.get('X-Height')}",
)
