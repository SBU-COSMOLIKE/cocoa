This folder holds the example project's SLURM job scripts (EXAMPLE_*.sbatch)
and the plotting scripts of its chains, minima and profiles (EXAMPLE_PLOT_*.py
and EXAMPLE_MIN_COMPARE_CONV.py).

In a Cosmolike project, this folder also holds compile_NAME.sh, start_NAME.sh
and stop_NAME.sh, where NAME is the project folder name. The scripts
installation_scripts/compile_all_projects.sh and start_all_projects.sh run
compile_NAME.sh and start_NAME.sh for every project folder except example.

stop_cocoa.sh does not run stop_NAME.sh. It removes the project links itself,
through installation_scripts/managed_links.py, and clears the keys listed in
installation_scripts/flags_impl_unset_keys.sh. A key that start_NAME.sh
exports therefore stays after stop unless that file lists it.
