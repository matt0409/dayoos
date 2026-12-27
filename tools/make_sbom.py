#!/usr/bin/env python3
"""Generate an SPDX 2.3 JSON SBOM for a Dayo OS image.

Sources, in preference order:
  1. a built image manifest (`packages-<arch>-<suite>.manifest.txt`,
     `name<TAB>version` per line from dpkg-query — written by hook 95
     inside the image and copied to out/ at build time): real versions;
  2. otherwise the build package list (`build/packages.<suite>.list`):
     names only, versions recorded as NOASSERTION — the SBOM says so
     in its document comment rather than inventing versions.

Dayo's own packages (dayoos-*) are recorded with supplier
"DAYO OS Project" and license MIT (the repo LICENSE). All other
components are recorded with NOASSERTION licensing: their copyright
and license files ship inside the image at
/usr/share/doc/<package>/copyright (see
docs/LICENSES-AND-ATTRIBUTIONS.md).

Usage:
  make_sbom.py [--list build/packages.trixie.list]
               [--manifest out/packages-amd64-trixie.manifest.txt]
               [--suite trixie] [--arch amd64]
               [--version 1.0.0] [--codename Aurora]
               --out release/dayoos-1.0.0-trixie-amd64.spdx.json
"""

import argparse
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

DAYO_PREFIXES = ("dayoos-", "dayo-")


def sanitize(name):
    return re.sub(r"[^A-Za-z0-9.\-]+", "-", name)


def load_packages(list_path, manifest_path):
    """Return {name: version-or-None}."""
    packages = {}
    if manifest_path and Path(manifest_path).is_file():
        for line in Path(manifest_path).read_text().splitlines():
            parts = line.split("\t") if "\t" in line else line.split()
            if len(parts) >= 2:
                packages[parts[0].strip()] = parts[1].strip()
            elif len(parts) == 1 and parts[0].strip():
                packages[parts[0].strip()] = None
        source = f"built image manifest {manifest_path}"
        return packages, source
    for line in Path(list_path).read_text().splitlines():
        name = line.strip()
        if name and not name.startswith("#"):
            packages[name] = None
    return packages, f"build package list {list_path} (versions NOASSERTION)"


def build_sbom(packages, source, suite, arch, version, codename, channel,
               created):
    root_id = "SPDXRef-dayo-root"
    doc_name = f"dayoos-{version}-{suite}-{arch}"
    pkgs = [{
        "SPDXID": root_id,
        "name": f"dayoos-{version}",
        "versionInfo": version,
        "supplier": "Organization: DAYO OS Project",
        "downloadLocation": "NOASSERTION",
        "filesAnalyzed": False,
        "comment": (f'Dayo OS {version} "{codename}" ({channel}) ' 
                    f"root package for {suite}/{arch}. Source of "
                    f"inventory: {source}."),
    }]
    relationships = [{"spdxElementId": "SPDXRef-DOCUMENT",
                      "relationshipType": "DESCRIBES",
                      "relatedSpdxElement": root_id}]
    for name in sorted(packages):
        ver = packages[name]
        spdx_id = f"SPDXRef-pkg-{sanitize(name)}"
        is_dayo = name.startswith(DAYO_PREFIXES)
        version_ref = ver or "NOASSERTION"
        purl_version = ver if ver else ""
        entry = {
            "SPDXID": spdx_id,
            "name": name,
            "versionInfo": version_ref,
            "supplier": ("Organization: DAYO OS Project" if is_dayo
                         else "NOASSERTION"),
            "downloadLocation": "NOASSERTION",
            "filesAnalyzed": False,
            "licenseConcluded": "MIT" if is_dayo else "NOASSERTION",
            "licenseInfoFromFiles": (["MIT"] if is_dayo else []),
            "externalRefs": [{
                "referenceCategory": "PACKAGE-MANAGER",
                "referenceType": "purl",
                "referenceLocator": (
                    f"pkg:deb/debian/{name}@{purl_version}"
                    f"?arch={arch}&distro={suite}"),
            }],
            "comment": ("Dayo OS original component (repo LICENSE: MIT)."
                        if is_dayo else
                        "Upstream Debian component; see "
                        f"/usr/share/doc/{name}/copyright in the image."
                        ),
        }
        pkgs.append(entry)
        relationships.append({
            "spdxElementId": root_id,
            "relationshipType": "CONTAINS",
            "relatedSpdxElement": spdx_id,
        })
    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": doc_name,
        "documentNamespace": (
            f"https://github.com/matt0409/dayoos/releases/"
            f"{doc_name}-{uuid.uuid5(uuid.NAMESPACE_URL, doc_name)}"),
        "creationInfo": {
            "created": created,
            "creators": ["Tool: dayoos-make-sbom (tools/make_sbom.py)",
                         "Organization: DAYO OS Project"],
            "comment": (f"Inventory source: {source}. Licensing for "
                        "non-Dayo components is NOASSERTION here; "
                        "authoritative copyright/license files ship "
                        "in the image under /usr/share/doc/*/copyright."),
        },
        "packages": pkgs,
        "relationships": relationships,
        "documentDescribes": [root_id],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(prog="make_sbom.py")
    parser.add_argument("--list", default="build/packages.trixie.list")
    parser.add_argument("--manifest")
    parser.add_argument("--suite", default="trixie")
    parser.add_argument("--arch", default="amd64")
    parser.add_argument("--version",
                        default=os.environ.get("DAYOOS_VERSION", "1.0.0"))
    parser.add_argument("--codename", default="Aurora")
    parser.add_argument("--channel", default="development")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    packages, source = load_packages(args.list, args.manifest)
    if not packages:
        print("error: no packages found in input", file=sys.stderr)
        return 1
    created = os.environ.get(
        "DAYO_SBOM_CREATED",
        datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    sbom = build_sbom(packages, source, args.suite, args.arch,
                      args.version, args.codename, args.channel, created)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sbom, indent=2) + "\n")
    print(f"wrote {out} ({len(packages)} components, source: {source})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
