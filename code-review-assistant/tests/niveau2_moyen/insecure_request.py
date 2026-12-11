import requests


def fetch(url):
    response = requests.get(url, verify=False)
    return response.json()
