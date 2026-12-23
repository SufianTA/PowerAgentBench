"""Run the separately registered Polish extension using the frozen native harness."""
import os
from pathlib import Path
import transfer

if __name__ == "__main__":
    if os.environ["SWEEP_CASE"] != "case2746wop":
        raise ValueError("This protocol selects the Polish winter off-peak benchmark")
    transfer.NAMES = ("case2746wop",)
    transfer.main()
