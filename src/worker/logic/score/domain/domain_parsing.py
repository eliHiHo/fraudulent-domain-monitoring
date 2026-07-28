import ipaddress
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional
from urllib.parse import urlparse

import tldextract

# Offline-Extractor: kein Netzwerk-Download der Suffix-Liste. Verwendet den mit
# tldextract ausgelieferten PSL-Snapshot, geteilt prozessweit.
_TLD_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=())


@dataclass(frozen=True)
class ParsedDomain:
    """Strukturierte Darstellung einer Domain.

    - host: voller Hostname, lowercased, ohne Port/Trailing-Dot.
    - subdomain: alles links vom registrierbaren Label (z. B. www.login).
    - domain: registrierbares Label / SLD (z. B. paypal).
    - suffix: eTLD inkl. mehrteiliger Suffixe (z. B. co.uk).
    - is_ip: True, wenn der Host eine IPv4-Adresse ist.
    """
    host: str
    subdomain: str
    domain: str
    suffix: str
    is_ip: bool

    @property
    def registered_domain(self) -> str:
        if not self.domain:
            return ""
        return f"{self.domain}.{self.suffix}" if self.suffix else self.domain


@lru_cache(maxsize=4096)
def parse_domain(url: str) -> Optional[ParsedDomain]:
    """Parst eine URL oder einen Hostnamen robust via Public Suffix List."""
    if not url:
        return None
    raw = url.strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = "http://" + raw

    try:
        parsed = urlparse(raw)
    except ValueError:
        return None

    host = (parsed.hostname or "").lower().strip().strip(".")
    if not host:
        return None

    try:
        ipaddress.IPv4Address(host)
        return ParsedDomain(host=host, subdomain="", domain=host, suffix="", is_ip=True)
    except ValueError:
        pass

    ext = _TLD_EXTRACTOR(host)
    return ParsedDomain(
        host=host,
        subdomain=ext.subdomain.lower(),
        domain=ext.domain.lower(),
        suffix=ext.suffix.lower(),
        is_ip=False,
    )
