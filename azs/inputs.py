"""What a folder of Terraform asks for.

azs reads the variables a layer or blueprint declares and gives it the ones it
knows, so that no list of inputs is kept by hand beside the code.
"""

import re
from pathlib import Path

# Every input azs can give, by what the Terraform is applied to. A blueprint's
# other variables are its settings, set per workload in the landing zone file.
PROVIDED = {
    "tenant": ("tenant", "tags", "config", "state"),
    "landing-zone": ("tenant", "platform_contract", "landing_zone", "required_private_dns_zones", "tags"),
    "access-contract": ("tenant", "access_contract", "tags"),
    "workload": ("tenant", "platform_contract", "landing_zone", "workload", "tags"),
}

_VARIABLE = re.compile(r'^[ \t]*variable[ \t]+"([^"]+)"[ \t]*\{', re.MULTILINE)
_NEXT_BLOCK = re.compile(
    r"^[ \t]*(?:variable|output|locals|resource|data|module|terraform|provider|check|moved|import|removed)\b[^\n=]*\{",
    re.MULTILINE,
)
_DEFAULT = re.compile(r"\bdefault\s*=")


def declared_variables(folder):
    """{name: True if it has no default} for the Terraform root module in `folder`.

    This reads the text rather than parsing it. Where it is unsure it calls a
    variable optional, which leaves the engine to ask for the value at plan.
    """
    found = {}
    for path in sorted(Path(folder).glob("*.tf")):
        text = path.read_text(encoding="utf-8-sig")
        for match in _VARIABLE.finditer(text):
            following = _NEXT_BLOCK.search(text, match.end())
            block = text[match.end() : following.start() if following else len(text)]
            found[match.group(1)] = not _DEFAULT.search(block)
    return found


def has_terraform(folder):
    return any(Path(folder).glob("*.tf"))
