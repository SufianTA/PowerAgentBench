# PowerGrid Validation standalone source

The [Git bundle](powergrid-validation.bundle) contains the complete, independent repository history at `b398c615f6c5296a591d6941433001463bcb9764`. Clone the downloaded file with `git clone --branch main powergrid-validation.bundle powergrid-validation`.

The repository includes the source-aware pandapower solver, the terminal attribution tool, and a command to compare two metered reports against their original input model. Run `python studies/case300.py` after installing `solver/requirements.txt` to reproduce the 300-bus, 411-branch comparison against the archived native MATPOWER solution. Contributions and the original release licenses are documented in the checkout.

The archive SHA-256 is `95b4df013785f13aa0495f56d4fcf532ee8e04c1a7313194bcd57fb1fb970bf9`.
