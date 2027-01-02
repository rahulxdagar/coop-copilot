"""Two things that the daily email puts first: jobs close to home, and jobs at energy companies."""

import re

from coop.models import Posting

HOME = "Ottawa"
_NEAR_HOME = re.compile(
    r"\b(ottawa|kanata|nepean|gatineau|orl[eé]ans|stittsville|barrhaven|arnprior|chalk river|petawawa"
    r"|carleton place)\b",
    re.IGNORECASE,
)
# "Orleans" is also a city in the United States, and "Ottawa" is one in Illinois and in Kansas.
_ELSEWHERE = re.compile(r"\b(new orleans|louisiana|illinois|kansas|ohio|united states|usa)\b", re.IGNORECASE)

_COMPANIES = (
    # Oil and gas. Lists write some names as one word, such as "gibsonenergy".
    "shell", "shell canada.*", "chevron.*", "suncor.*", "enbridge.*", "cenovus.*", "imperial",
    "imperial oil.*",
    "exxon ?mobil.*", "canadian natural.*", "trans ?mountain.*", "pembina.*", "conocophillips.*", "ovintiv.*",
    "totalenergies.*", "bp", "bp canada", "slb.*", "schlumberger.*", "halliburton.*", "baker ?hughes.*",
    "weatherford.*", "technipfmc.*", "keyera.*", "parkland", "parkland corporation", "nova chemicals.*",
    "arc resources.*", "tourmaline.*", "inter ?pipeline.*", "plains", "plains midstream.*", "petronas.*",
    "cnooc.*", "lng canada.*", "woodfibre.*", "altagas.*", "wolf midstream.*", "worley.*", "equinor.*",
    # Electricity
    "opg", "bruce ?power.*", "powertech labs.*", "saskpower.*", "enmax.*", "epcor.*", "atco", "atco .*",
    "fortis ?(bc|alberta).*", "transalta.*", "capital ?power.*", "ieso", "independent electricity.*",
    "alectra.*", "nb power.*", "nova scotia power.*", "emera", "emera inc.*", "alberta electric.*",
    "cameco.*",
    "candu.*", "westinghouse.*", "ge vernova.*", "brookfield renewable.*", "northland ?power.*", "innergex.*",
    "boralex.*", "edf", "edf .*", "engie.*", "terraform power.*", "hydrostor.*", "orennia.*",
    "spartan controls.*",
)  # fmt: skip
_ENERGY = re.compile("|".join(_COMPANIES), re.IGNORECASE)
# Names that say it, such as "TC Energy", "Hydro Ottawa", "hydroottawa" and "Ontario Power Generation".
_SAYS_IT = re.compile(
    r"energy\b|\bhydro|\b(petroleum|pipelines?|nuclear|power generation|oil (and|&) gas)\b", re.IGNORECASE
)


def is_near_home(posting: Posting) -> bool:
    return any(_NEAR_HOME.search(place) and not _ELSEWHERE.search(place) for place in posting.locations)


def is_energy(company: str) -> bool:
    return bool(_ENERGY.fullmatch(company.strip()) or _SAYS_IT.search(company))
