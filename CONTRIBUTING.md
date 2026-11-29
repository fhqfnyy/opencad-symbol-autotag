# Contributing

Use Python 3.10+ and install `.[library]`. Run `python -m unittest discover -s tests -v`.
For native tests set `OPENCAD_EXE` to your installed executable. Submit changes by pull request.

Include a small synthetic reproduction when reporting a numbering problem. Do not upload confidential
drawings, automation descriptors, access tokens or unsanitized logs. Tests should verify user-visible
numbering behavior, geometry preservation and state/race boundaries.

Runtime code must keep connections on loopback, reuse the editor's authentication, avoid logging
entity data, and never silently overwrite source libraries or retroactively renumber existing drawings.
