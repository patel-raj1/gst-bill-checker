"""Recognises the same person for one day, so that a new copy of the demo does not give new uploads."""

import hashlib
import hmac
import ipaddress
import logging

from fastapi import Depends, Request

from app.config import settings
from app.models import Workspace
from app.workspaces import current_workspace

log = logging.getLogger(__name__)


def person_key(address: str) -> str:
    """The address itself is never stored, only a scrambled form that cannot be turned back without the server's secret."""
    ip = ipaddress.ip_address(address)
    if ip.version == 6 and ip.ipv4_mapped:  # ::ffff:203.0.113.1 is only another way to write 203.0.113.1
        ip = ip.ipv4_mapped
    if ip.version == 6:  # one home or phone gets a whole /64 block and can change inside it
        ip = ipaddress.ip_network((ip, 64), strict=False).network_address
    return hmac.new(settings.database_url.encode(), str(ip).encode(), hashlib.sha256).hexdigest()[:32]


def current_person(request: Request, workspace: Workspace = Depends(current_workspace)) -> str:
    if settings.client_ip_header:
        address = request.headers.get(settings.client_ip_header, "")
    else:
        address = request.client.host if request.client else ""
    try:
        return person_key(address.strip())
    except ValueError:
        if settings.client_ip_header:
            log.warning("No visitor address in the %s header, so uploads are counted per copy", settings.client_ip_header)
        return f"copy-{workspace.id}"  # never one shared name for everybody: that would lock all visitors out together
