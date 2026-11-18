# SPDX-License-Identifier: Apache-2.0
"""Allow ``python -m codersforge``."""

import sys

from codersforge.cli import main

sys.exit(main())
