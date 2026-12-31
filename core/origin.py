"""Validate managed, standard-port HTTPS deployment targets."""

import re


def site_host(origin):
    if not re.fullmatch(r"https://(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", origin):
        raise ValueError("Expected an HTTPS origin with a lowercase DNS name and no path or port")
    return origin[8:]
