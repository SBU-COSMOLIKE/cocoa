<p align="center">
<img width="780" alt="Screenshot 2024-09-16 at 10 55 14 PM" src="https://github.com/user-attachments/assets/f327e3bf-22c7-46e4-9bb5-14c8e7afc4c1">
</p>

# Table of contents
1. [Overview](#overview) 
2. [Installation of core packages](#required_packages_conda)
3. [Installation and Compilation of external modules](#cobaya_base_code)
4. [Running Examples](#cobaya_base_code_examples)
5. [Running ML emulators](#cobaya_base_code_examples_emul)
6. [Running Hybrid Cosmolike-ML emulators](#cobaya_base_code_examples_emul2)
7. [Creating Cosmolike projects (external readme)](Cocoa/projects/)
8. [Integrating external codes as Cobaya theory blocks (external readme)](Cocoa/external_modules/code/)
9. [CoCoA performance · v5.11 and the v6.0 candidate](#performance)
10. [Credits](#appendix_proper_credits)

### Common questions raised by developers

11. [Appendices about Conda](#appendix_conda)
    1. [FAQ: How can users install Conda?](#overview_miniforge)
    2. [FAQ: How can users install the Cocoa Conda environment via conda-lock (better reproducibility)?](#install_conda_env_condalock)
    3. [FAQ: How can users deal with Conda conflicts (macOS): a possible solution](#macos_solve_conda_conficts)
12. [Appendices about Git](#appendix_git)
    1. [FAQ: How can developers develop from a Git tag?](#dev_from_tag)
    2. [FAQ: How can developers push changes to the Cocoa main branch?](#push_main)
13. [Appendices about Cocoa run](#appendix_cocoa_run)
    1. [FAQ: How can users debug Cocoa Installation? Suggested steps](#running_wrong)
    2. [FAQ: How can users compile a single external module (not involving Cosmolike)?](#appendix_compile_separately)
    3. [FAQ: How can users install Cosmolike projects?](#appendix_compile_cosmolike_separately)
    4. [FAQ: How can users run Cocoa with Docker?](#appendix_jupyter_whovian)
    5. [FAQ: How can users set the appropriate environment for ML?](#ml_emulators)
14. [Advanced Appendices](#appendix_additional)
    1. [FAQ: How can users download additional likelihood data? (external readme)](Cocoa/external_modules/data)
    2. [FAQ: Where do users find common FAQs about external modules? (external readme)](Cocoa/external_modules/code)
    3. [FAQ: Where do users find common FAQs about Cosmolike? (external readme)](Cocoa/projects/)
    4. [FAQ: Note on Planck-2018 low-ell SimAll EE and Gibbs TT likelihoods?](#planck2018lowell)
    5. [Retrying Git downloads](#retrying_git_downloads)

# Overview <a name="overview"></a>

Cocoa allows users to run [CosmoLike](https://github.com/CosmoLike) routines inside the [Cobaya](https://github.com/CobayaSampler) framework. [CosmoLike](https://github.com/CosmoLike) can analyze data from the [Dark Energy Survey](https://www.darkenergysurvey.org) and simulate future multi-probe analyses for LSST and the Roman Space Telescope. 

Besides integrating [Cobaya](https://github.com/CobayaSampler) and [CosmoLike](https://github.com/CosmoLike), Cocoa introduces shell scripts that allow users to containerize [Cobaya](https://github.com/CobayaSampler), the Boltzmann codes, and multiple likelihoods. The container structure of Cocoa ensures that users can adopt consistent versions for the Fortran/C/C++ compilers and libraries across multiple machines. Such a systematic approach greatly simplifies the debugging process. 

Our scripts never install packages or Python modules in a global folder such as `$HOME/.local`. Here, `$HOME` denotes a shell environment variable that points to the user's home folder. Doing so would force Cocoa packages to be global to the user, possibly breaking environments. Our scripts enable users to work on multiple Cocoa instances simultaneously, similar to what was possible with [CosmoMC](https://github.com/cmbant/CosmoMC). 

This README file presents basic and advanced instructions for installing all [Cobaya](https://github.com/CobayaSampler) and [CosmoLike](https://github.com/CosmoLike) components **on Linux** or **macOS-arm**.

# Installation of core packages <a name="required_packages_conda"></a>

Core packages include compilers and numerical libraries that users typically do not modify.

Use **Mamba** to create a new `cocoa` environment. If your Conda installation
provides the `libmamba` solver without the `mamba` command, the instructions
below use that solver directly. Neither route installs packages into `base`.

**Step :zero:** Use Bash for the commands in this README. If you use zsh,
type `bash` first. If you need Conda, [install Miniforge](#overview_miniforge).

**Step :one:** Activate Conda and check the existing environments.

    conda activate base
    conda env list

These steps create a new environment. If `cocoa` already exists, stop here
and check its location before deciding whether to reuse it. Otherwise,
keep the same terminal open for the following steps.

**Step :two:** Select the file for your platform.

  - Linux (x86-64)

        cocoa_file=cocoapy311.yml

  - macOS (Apple silicon)

        cocoa_file=cocoapy311-osxarm-base.yml

If you already cloned CoCoA, run the remaining commands from the directory
containing this README and use the file in that checkout. Otherwise, download
the file from the main branch into an empty working directory.

    if [ ! -f "$cocoa_file" ]; then
        curl -fLO "https://raw.githubusercontent.com/SBU-COSMOLIKE/cocoa/refs/heads/main/$cocoa_file"
    fi

**Step :three:** Create the environment. Activate it only after creation succeeds.

    if command -v mamba >/dev/null; then
        mamba env create --name cocoa --file="$cocoa_file"
    else
        CONDA_SOLVER=libmamba conda env create --name cocoa --file="$cocoa_file"
    fi && conda activate cocoa && python --version && python -m pip check

Expect `Python 3.11.12` and `No broken requirements found.` Stop here if
creation or either check fails.

> [!TIP]
> If Conda cannot find the `libmamba` solver, use a [separate Miniforge installation](#overview_miniforge).

**Step :four:** The first time you activate `cocoa`, create the symbolic links for your platform.

  - Linux

        ln -s "${CONDA_PREFIX}"/bin/x86_64-conda-linux-gnu-gcc "${CONDA_PREFIX}"/bin/gcc
        ln -s "${CONDA_PREFIX}"/bin/x86_64-conda-linux-gnu-g++ "${CONDA_PREFIX}"/bin/g++
        ln -s "${CONDA_PREFIX}"/bin/x86_64-conda-linux-gnu-gfortran "${CONDA_PREFIX}"/bin/gfortran
        ln -s "${CONDA_PREFIX}"/bin/x86_64-conda-linux-gnu-gcc-ar "${CONDA_PREFIX}"/bin/gcc-ar
        ln -s "${CONDA_PREFIX}"/bin/x86_64-conda-linux-gnu-gcc-ranlib "${CONDA_PREFIX}"/bin/gcc-ranlib

  - macOS (Apple silicon)

        ln -s "${CONDA_PREFIX}"/bin/clang "${CONDA_PREFIX}"/bin/gcc
        ln -s "${CONDA_PREFIX}"/bin/clang++ "${CONDA_PREFIX}"/bin/g++

**Step :five:** Set up Git LFS once while `cocoa` is active.

    git-lfs install

# Installation and Compilation of external modules <a name="cobaya_base_code"></a>

In this section, we assume users have previously activated the Cocoa conda environment.

**Step :one:** If you already cloned CoCoA, enter the `Cocoa` directory from the repository root.

    cd Cocoa

For a new checkout, run these commands instead.

    git clone https://github.com/SBU-COSMOLIKE/cocoa.git cocoa && cd cocoa/Cocoa

**Step :two:**: Run the script `setup_cocoa.sh` via

    source setup_cocoa.sh

This script downloads and decompresses external modules, which require internet access (on an HPC, this typically means running `setup_cocoa.sh` on the login node).

Cocoa does not install all the available external modules by default. If the user needs additional packages, please refer to the appendix [FAQ: How can users compile a single external module (not involving Cosmolike)?](#appendix_compile_separately).

**Step :three:**: Run the script `compile_cocoa.sh` by typing 

    source compile_cocoa.sh
    
This script compiles external modules selected for installation on `set_installation_options.sh` (e.g., CAMB) and does not require internet access. 
Code compilation is CPU-intensive; therefore, running  `compile_cocoa.sh` on a cluster login node may violate HPC policy. 

On Linux clusters where the `Cocoa` folder sits on NFS or GPFS, the shared file systems of many clusters, Cocoa detects it by itself. It then writes no new Python bytecode (`.pyc` files) into that file system, and a Slurm job keeps these files in the memory of each of its compute nodes instead. `compile_cocoa.sh` builds the Cosmolike project libraries in a temporary folder in memory and then installs them. Wheels are installed unchanged. The commands do not change, and installations on a local disk or any other file system are not affected. See the [installation guide's FAQ on NFS and GPFS](Cocoa/installation_scripts/README.md#faq-nfs-gpfs).

Users can now proceed to **the next section**.

> [!Warning]
> On every file system, run `setup_cocoa.sh`, `compile_cocoa.sh` or a single setup or compile script only when no running, queued or requeued job and no other terminal depends on this installation. Installing replaces files that running programs read.

> [!NOTE]
> When rerunning `setup_cocoa.sh`, Cocoa will not redownload previously installed packages.
> To force this behavior, use `--soft`, `--hard`, `--aggressive`, `--extreme`, or `--purge` flags.
>
> - --soft: force new download of the `THEORY` and `ML` script blocks (it spares `cosmolike_core` and all projects)
> - --hard: force new download of `THEORY`, `ML`, and `LIKELIHOOD` script blocks (it spares `cosmolike_core` and all projects)
> - --aggressive: force new download of `THEORY`, `ML`, `LIKELIHOOD`, and CORE script blocks (it spares `cosmolike_core` and all projects)
> - --extreme: force new download of `THEORY`, `ML`, `LIKELIHOOD`, `CORE`, and `DATA` script blocks (it spares `cosmolike_core` and all projects)
> - --purge: force new download of all packages (beware of the loss of uncommitted work associated with `cosmolike_core` and all projects)
>

> [!NOTE]
> When rerunning `compile_cocoa.sh`, Cocoa will not recompile previously compiled packages, except for cosmolike projects.
> To force this behavior, use `--soft`, `--hard` or `--aggressive` flags. 
>
> - --soft: recompile `THEORY`, `ML` script blocks and all `Cosmolike Projects`. 
> - --hard: recompile `THEORY`, `ML` and `LIKELIHOOD` script blocks and all `Cosmolike Projects`.
> - --aggressive: recompile `THEORY`, `ML`, `LIKELIHOOD`, and `CORE` script blocks and all `Cosmolike Projects`.
>
 
# Running Examples  <a name="cobaya_base_code_examples"></a>

We assume that users are still in the Conda cocoa environment from the previous `conda activate cocoa` command, and that users switch to bash, and that you are in the cocoa main folder `cocoa/Cocoa`.

 **Step :one:**: Activate the private Python environment by sourcing the script `start_cocoa.sh`

    source start_cocoa.sh

Users will see a terminal like this: `$(cocoa)(.local)`. *This is a feature, not a bug*!

> [!NOTE]
> *This is a feature, not a bug*! Why did we choose to work with two distinct shell environments, `(cocoa)` and `(.local)`? Our scripts enable users to work on multiple Cocoa instances.
> In each instance, our scripts install packages at
>
>      Cocoa/.local/bin
>      Cocoa/.local/include
>      Cocoa/.local/lib
>      Cocoa/.local/share
>

> [!Warning]
> **Never run plain `source stop_cocoa.sh` while a chain is running.** Cocoa cannot tell whether another terminal or a running, queued or requeued job uses the checkout. If anything else may still need it, deactivate only this terminal and keep the project and theory links with
>
>     source stop_cocoa.sh --preserve-links
>
> Use plain `source stop_cocoa.sh` for cleanup only when the checkout is idle. Run it at an interactive prompt in this checkout's `Cocoa` folder outside a Slurm job. It removes managed links even if no checkout is active, for example after a failed start. A different active checkout, a script, a shell function, a subshell or an argument prevents link removal. A mistyped option prints the usage, still restores the terminal, keeps the links and returns an error. Neither form deletes `.local` or `chains/`.
>
> To recreate missing links, run `source start_cocoa.sh` again. If a changed `*_NAME` key causes an "Occupied link path" error, wait until the checkout is idle, run plain `source stop_cocoa.sh`, then start again. `AXION_HMCODE_NAME` is the exception, because it also names the link. Run plain stop with the old value still active, before changing the key. Check any remaining links and files before changing them.

 **Step :two:**: Select the number of OpenMP cores (below, we set it to 8).

  - Linux
    
        export OMP_NUM_THREADS=8; export OMP_PROC_BIND=close; \
        export OMP_PLACES=cores; export OMP_DYNAMIC=FALSE; \
        export OPENBLAS_NUM_THREADS=1; export MKL_NUM_THREADS=1

  - macOS (arm)
    
        export OMP_NUM_THREADS=8; export OMP_PROC_BIND=disabled; \
        export OMP_PLACES=cores; export OMP_DYNAMIC=FALSE; \
        export OPENBLAS_NUM_THREADS=1; export MKL_NUM_THREADS=1
    
## Examples not involving Cosmolike

 **Step :three:**: The folder `projects/example` contains a few examples involving different likelihoods. So, run the `cobaya-run` on the first example following the commands below.

> [!Warning] 
> (Linux only) In some HPC nodes, `numa` can cause you problems. If that is the case,
> replace `numa` with `slot`

- **One model evaluation**:

  - Linux
  
        "${CONDA_PREFIX}"/bin/mpirun -n 1 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by numa:pe=${OMP_NUM_THREADS} \
          cobaya-run ./projects/example/EXAMPLE_EVALUATE1.yaml -f

  - macOS (arm)
  
        mpirun -n 1 --oversubscribe \
          cobaya-run ./projects/example/EXAMPLE_EVALUATE1.yaml -f
    
- **MCMC (Metropolis-Hastings Algorithm)**:

  - Linux
  
        "${CONDA_PREFIX}"/bin/mpirun -n 4 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by numa:pe=${OMP_NUM_THREADS} \
          cobaya-run ./projects/example/EXAMPLE_MCMC1.yaml -f

  - macOS (arm)

        mpirun -n 4 --oversubscribe \
          cobaya-run ./projects/example/EXAMPLE_MCMC1.yaml -f

## Examples involving Cosmolike

Cocoa enables its registered Cosmolike projects by default. To change that selection, see [FAQ: How can users install Cosmolike projects?](#appendix_compile_cosmolike_separately).

 **Step :three:**: The folder `projects/lsst_y1` contains a dozen examples involving different combinations of two-point correlation functions. So, run the `cobaya-run` on the first example following the commands below.

- **One model evaluation**:

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 1 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by numa:pe=${OMP_NUM_THREADS} \
          cobaya-run ./projects/lsst_y1/EXAMPLE_EVALUATE1.yaml -f

  - macOS (arm)

        mpirun -n 1 --oversubscribe \
          cobaya-run ./projects/lsst_y1/EXAMPLE_EVALUATE1.yaml -f

- **MCMC (Metropolis-Hastings Algorithm)**:

  - Linux
    
        "${CONDA_PREFIX}"/bin/mpirun -n 4 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by numa:pe=${OMP_NUM_THREADS} \
          cobaya-run ./projects/lsst_y1/mcmc/EXAMPLE_MCMC1.yaml -f

  - macOS (arm)

        mpirun -n 4 --oversubscribe \
          cobaya-run ./projects/lsst_y1/mcmc/EXAMPLE_MCMC1.yaml -f

### How long a Cosmolike evaluation takes <a name="cosmolike_timings"></a>

The two tables below give the time of one data vector and of one
covariance for the Cosmolike projects they list, measured with Cocoa on one
machine. DES 3PCF has a data-vector time only. Use the tables to see what a
step costs. They are not speeds that hold on every
computer: the clock frequency of a processor changes with its load.

- **Machine:** an Intel Xeon 6527P, one socket with 24 physical cores,
  under Ubuntu 24.04.5 LTS. Each calculation ran with eight OpenMP threads
  on eight fixed physical cores and one BLAS thread.
- **Clock:** each time is the mean of ten evaluations after two warm-up
  evaluations that are not timed.
- **Data vector:** each evaluation changes A<sub>s</sub>, the amplitude of
  the primordial power spectrum. It calls the production functions of the
  project with CAMB inputs and the tested MCMC settings. The time leaves
  out CAMB itself. For DES 3PCF it includes the BiHalofit bispectrum and
  the likelihood.
- **Covariance:** each evaluation builds the Gaussian, super-sample (SSC)
  and connected non-Gaussian (cNG) parts again at a fixed cosmology. The
  time leaves out the initialization.

The time of one data vector, in seconds, for each project and
intrinsic-alignment model. A dash marks a model that was not timed.
[Record](cocoa_installation_libraries/notes/cosmolike_timings_xeon_6527p.json)

| Project | NLA (s) | TATT (s) |
|---|---:|---:|
| LSST Y1 3×2pt | 0.035 | 0.039 |
| Roman Real 3×2pt | 0.046 | 0.049 |
| Roman Fourier 3×2pt | 0.070 | 0.079 |
| DES Y3 3×2pt | 0.031 | 0.034 |
| DES × Planck optical 3×2pt | 0.030 | 0.033 |
| DES × Planck 6×2pt with CMB lensing | 0.032 | 0.035 |
| DES Cluster 4×2pt + N | 0.088 | — |
| DES Cluster 6×2pt + N | 0.136 | — |
| DES 3PCF joint shear and aperture mass | 0.438 | 0.703 |

The time of one covariance, in seconds, and the number of rows of the full
data vector before the scale cuts.
[Record](cocoa_installation_libraries/notes/cosmolike_timings_xeon_6527p.json)

| Project | Rows before cuts | G + SSC + cNG (s) |
|---|---:|---:|
| LSST Y1 | 1,560 | 6.8 |
| Roman Real | 2,115 | 6.7 |
| Roman Fourier | 1,485 | 3.3 |
| DES Y3 | 900 | 5.2 |
| DES × Planck optical | 1,500 | 5.7 |
| DES Cluster 4×2pt + N | 1,872 | 14.3 |
| DES Cluster 6×2pt + N | 2,812 | 15.0 |

- The 4×2pt + N covariance selects its 1,872 rows from the same full
  construction as the 6×2pt + N one.
- The optical covariance has no CMB-lensing block, so DES × Planck has one
  row, the optical 3×2pt.

### Running Jupyter Notebooks

Assuming Cocoa is installed on a local (not remote!) machine, type the command below after step :two: to run Jupyter Notebooks.

     jupyter notebook --no-browser --port=8888

 The terminal will then show a message similar to the following template:

     (...)
     [... NotebookApp] Jupyter Notebook 6.1.1 is running at:
     [... NotebookApp] http://f0a13949f6b5:8888/?token=XXX
     [... NotebookApp] or http://127.0.0.1:8888/?token=XXX
     [... NotebookApp] Use Control-C to stop this server and shut down all kernels (twice to skip confirmation).

 Now go to the local internet browser and type `http://127.0.0.1:8888/?token=XXX`, where XXX is the previously saved token displayed on the line
 
     [... NotebookApp] or http://127.0.0.1:8888/?token=XXX

 The project `lsst_y1` contains Jupyter notebook examples located at `projects/lsst_y1`.

# Running ML emulators <a name="cobaya_base_code_examples_emul"></a>

Cocoa contains a few transformer- and CNN-based neural network emulators capable of simulating the CMB, cosmolike outputs, matter power spectrum, and distances. We provide a few scripts that exemplify their API. Before running `setup_cocoa.sh` and `compile_cocoa.sh`, comment out the skip keys for the packages each example needs. The `IGNORE_LIPOP_LIKELIHOOD_CODE` and `IGNORE_LIPOP_CMB_DATA` keys are active by default. Comment them to install LiPOP and its data. Check the other keys against `set_installation_options.sh` for the examples you plan to run.

      [Adapted from Cocoa/set_installation_options.sh shell script] 
      # Comment a skip key to install that package. The block shows current defaults.
      #export IGNORE_EMULTRF_CODE=1              #SaraivanovZhongZhu (SZZ) transformer/CNN-based emulators
      #export IGNORE_EMULTRF_DATA=1            
      export IGNORE_LIPOP_LIKELIHOOD_CODE=1     # to run EXAMPLE_EMUL_(EVALUATE/MCMC/NAUTILUS/EMCEE1).yaml
      export IGNORE_LIPOP_CMB_DATA=1
      #export IGNORE_ACTDR6_CODE=1               # to run EXAMPLE_EMUL_(EVALUATE/MCMC/NAUTILUS/EMCEE1).yaml
      #export IGNORE_ACTDR6_DATA=1         
      #export IGNORE_NAUTILUS_SAMPLER_CODE=1     # to run projects/example/EXAMPLE_EMUL_NAUTILUS1.py
      #export IGNORE_POLYCHORD_SAMPLER_CODE=1    # to run projects/example/EXAMPLE_EMUL_POLY1.yaml
      #export IGNORE_GETDIST_CODE=1              # to run EXAMPLE_TENSION_METRICS.ipynb
      #export IGNORE_TENSIOMETER_CODE=1          # to run EXAMPLE_TENSION_METRICS.ipynb

Now, users must follow all the steps below.

 **Step :one:**: Activate the private Python environment by sourcing the script `start_cocoa.sh`

    source start_cocoa.sh

 **Step :two:**: Ensure OpenMP is **OFF**.

    export OMP_NUM_THREADS=1; export OPENBLAS_NUM_THREADS=1; export MKL_NUM_THREADS=1

 **Step :three:** Run `cobaya-run` on the first emulator example following the commands below.

- **One model evaluation**:

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 1 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by slot \
          cobaya-run ./projects/example/EXAMPLE_EMUL_EVALUATE1.yaml -f

  - macOS (arm)

        mpirun -n 1 --oversubscribe \
          cobaya-run ./projects/example/EXAMPLE_EMUL_EVALUATE1.yaml -f
    
- **MCMC (Metropolis-Hastings Algorithm)**:

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 4 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by slot \
          cobaya-run ./projects/example/EXAMPLE_EMUL_MCMC1.yaml -r

  - macOS (arm)

        mpirun -n 4 --oversubscribe \
          cobaya-run ./projects/example/EXAMPLE_EMUL_MCMC1.yaml -r

> [!Note]
> The examples below may require a large number of MPI workers. Before running them, it may be necessary to increase 
> the limit of threads that can be created (at *UofA/SBU HPC* type `ulimit -u 1000000`), otherwise users 
> may encounter the error `libgomp: Thread creation failed`

- **PolyChord**:

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 90 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          -x PATH -x LD_LIBRARY_PATH -x PYTHONPATH -x CONDA_PREFIX -x ROOTDIR \
          -x OMP_NUM_THREADS -x OMP_PROC_BIND -x OMP_PLACES -x OMP_DYNAMIC \
          -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS -x CLIK_PATH -x CLIK_DATA \
          -x CLIK_PLUGIN --mca mpi_yield_when_idle 1 \
          --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by slot \
          cobaya-run ./projects/example/EXAMPLE_EMUL_POLY1.yaml -r

  - macOS (arm)

        mpirun -n 12 --oversubscribe \
          cobaya-run ./projects/example/EXAMPLE_EMUL_POLY1.yaml -r
    
> [!NOTE]
> **Running on more than one node.**
>
> 1. **Network interface.** TCP must use an interface routable between compute
>    nodes. The tested UofA exclusion list is
>    `--mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0`; adapt it to the cluster.
>    On the tested UofA nodes this leaves `enp1s0f1np1` available.
>    Before launching, run `unset OMPI_MCA_btl_tcp_if_include` so an
>    inherited inclusion list cannot conflict with the explicit exclusion.
>    Keep `ib0` if routable IP-over-InfiniBand is the intended network. These
>    examples exchange parameter vectors and scalar scores, so communication
>    volume is small; actual scaling still depends on the machine.
> 2. **Environment.** Remote ranks need the same Cocoa paths and libraries:
>    `ROOTDIR`, `PATH`, `LD_LIBRARY_PATH`, `PYTHONPATH`, `CONDA_PREFIX`, OpenMP
>    and BLAS settings, and `CLIK_PATH`/`CLIK_DATA`/`CLIK_PLUGIN` when used.
>    Slurm normally exports the submitting environment (`--export=ALL`).
>    Explicit `-x` options also forward these variables with SSH launchers.
>    Activate Cocoa before launching; build/download flags do not replace
>    runtime paths. All nodes must see the same files at the same paths.
>    On an NFS or GPFS installation, if the launcher or the site filters the
>    environment of the ranks, also forward whichever of
>    `PYTHONPYCACHEPREFIX` and `PYTHONDONTWRITEBYTECODE` the shell exports,
>    for example `-x PYTHONPYCACHEPREFIX` (see the
>    [FAQ on Slurm jobs with NFS or GPFS](Cocoa/installation_scripts/README.md#faq-nfs-gpfs-jobs)).
> 3. **Slurm geometry.** Keep `ntasks-per-node × cpus-per-task` within the
>    allocated physical cores per node. Set `OMP_NUM_THREADS` to
>    `SLURM_CPUS_PER_TASK` and use `--map-by numa:pe=${OMP_NUM_THREADS}`.
>    The minimization, profile and Nautilus pool reserves one MPI rank as
>    coordinator; the remaining ranks evaluate the model.

Most `Nautilus`, `Minimizer`, `Profile`, and `Emcee` examples define a `yaml_string` in Python. `EXAMPLE_EMUL_NAUTILUS1.py` instead reads `projects/example/EXAMPLE_EMUL_NAUTILUS1.yaml` through the shared Nautilus driver.

- **Nautilus**:

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 90 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          -x PATH -x LD_LIBRARY_PATH -x PYTHONPATH -x CONDA_PREFIX -x ROOTDIR \
          -x OMP_NUM_THREADS -x OMP_PROC_BIND -x OMP_PLACES -x OMP_DYNAMIC \
          -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS -x CLIK_PATH -x CLIK_DATA \
          -x CLIK_PLUGIN --mca mpi_yield_when_idle 1 \
          --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by slot \
          python ./projects/example/EXAMPLE_EMUL_NAUTILUS1.py \
            --root ./projects/example/ --outroot "EXAMPLE_EMUL_NAUTILUS1"  \
            --nlive 2048 --neff 15000 --flive 0.01 --nnetworks 5

  - macOS (arm)

        mpirun -n 12 --oversubscribe \
          python ./projects/example/EXAMPLE_EMUL_NAUTILUS1.py \
          --root ./projects/example/ --outroot "EXAMPLE_EMUL_NAUTILUS1"  \
          --nlive 2048 --neff 15000 --flive 0.01 --nnetworks 5

> [!Warning]
> **Nautilus proposal generation can dominate the runtime.** A proposal is
> a candidate parameter point. Nautilus can reject many candidates before
> evaluating the likelihood, especially when sampling many parameters.
> These rejections do not increase the likelihood-evaluation count.
>
> For roughly 50 or more sampled parameters, the
> [original Nautilus paper (§5.3)](https://arxiv.org/html/2306.16923v1#S5.SS3)
> cautions: “we do not expect the current version of nautilus to work well”.
> The paper tested version 0.7; tuning these options does not guarantee
> efficient sampling at high dimension.
>
> - `--split-threshold 20`: try more subdivisions of the sampling region
>   than the default `100`. This can reduce wasted draws, but no value is
>   best for every model. Check convergence and agreement of the inferred
>   parameter distributions when tuning it.
> - `--parallel-sampler`: let the MPI workers also generate proposals and
>   train the proposal networks. Likelihood evaluations use the same workers.
>
> A resumed run inherits these settings unless explicitly overridden.
> Saved regions are restored unchanged; a new split threshold applies when
> Nautilus next builds a region. Proposal buffering can delay progress
> updates even while the workers are computing.

> [!NOTE]
> Nautilus targets 15,000 effective posterior samples by default. A few
> heavily weighted draws can give a small effective sample size even when
> many draws were saved.
>
> The default likelihood-evaluation budget is 5,000,000. Set
> `--maxfeval` to change the budget, for example for a short test.
> A run can reach this limit before its effective-sample target.
> Nautilus writes its checkpoint to `chains/outroot_checkpoint.hdf5`.
> Add `--resume` at the same output prefix to continue an unfinished run
> with matching settings. The budget includes earlier evaluations.

- **Emcee**:

  - Linux
    
        "${CONDA_PREFIX}"/bin/mpirun -n 21 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          -x PATH -x LD_LIBRARY_PATH -x PYTHONPATH -x CONDA_PREFIX -x ROOTDIR \
          -x OMP_NUM_THREADS -x OMP_PROC_BIND -x OMP_PLACES -x OMP_DYNAMIC \
          -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS -x CLIK_PATH -x CLIK_DATA \
          -x CLIK_PLUGIN --mca mpi_yield_when_idle 1 \
          --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by slot \
          python ./projects/example/EXAMPLE_EMUL_EMCEE1.py --root ./projects/example/ \
            --outroot "EXAMPLE_EMUL_EMCEE1" --maxfeval 80000

  - macOS (arm)

        mpirun -n 12 --oversubscribe \
          python ./projects/example/EXAMPLE_EMUL_EMCEE1.py \
          --root ./projects/example/ --outroot "EXAMPLE_EMUL_EMCEE1" --maxfeval 80000

  The number of steps per MPI worker is $n_{\mathrm{sw}} =  \mathrm{maxfeval}/n_{\mathrm{w}}$,
  with the number of walkers being $n_{\mathrm{w}}=\mathrm{max}(3n_{\mathrm{params}},n_{\mathrm{MPI}})$.
  For proper convergence, each walker should traverse 50 times its autocorrelation length ($`\tau`$),
  which is provided in the header of the output chain file. A reasonable rule of thumb is to assume
  $\tau > 200$ and therefore set $\mathrm{maxfeval} > 10,000 \times n_{\mathrm{w}}$.

  With these numbers, users may ask when `Emcee` is preferable to `Metropolis-Hastings`?
  Here are a few numbers based on a `Planck CMB (l < 396) + SN + BAO + LSST-Y1` chain with 38 parameters in total.
  1) `MH` achieves convergence with $n_{\mathrm{sw}} \sim 150,000$, but only requires four walkers.
  2) `Emcee` has $\tau \sim 300$, so it requires $n_{\mathrm{sw}} \sim 15,000$ when running with $n_{\mathrm{w}}=114$.
  
  Conclusion: `Emcee` requires $\sim 3$ more evaluations in this case, but the number of evaluations per MPI worker (assuming one MPI worker per walker) is reduced by $\sim 10$.
  Therefore, `Emcee` seems well-suited for cases where the evaluation of a single cosmology is time-consuming (and there is no slow/fast decomposition).

> [!NOTE]
> What if the user runs an `Emcee` chain with `--maxfeval` insufficient for convergence? `Emcee` creates a checkpoint at `chains/outroot.h5`.

- **Sampler Comparison**

  The script that generated the plot below is provided at `projects/example/scripts/EXAMPLE_PLOT_COMPARE_CHAINS.py`.

  <p align="center">
  <img width="750" height="750" alt="projects_example_sampler_comparison" src="https://github.com/user-attachments/assets/d3639673-36ea-4fd9-9c91-1f5b97845fe0" />
  </p>
  
- **Global Minimizer**:

  Our minimizer is a reimplementation of `Procoli`, developed by Karwal et al ([arXiv:2401.14225](https://arxiv.org/abs/2401.14225)) 

    - Linux

          "${CONDA_PREFIX}"/bin/mpirun -n 21 --oversubscribe \
            --mca pml ob1 --mca btl vader,tcp,self \
            -x PATH -x LD_LIBRARY_PATH -x PYTHONPATH -x CONDA_PREFIX -x ROOTDIR \
            -x OMP_NUM_THREADS -x OMP_PROC_BIND -x OMP_PLACES -x OMP_DYNAMIC \
            -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS -x CLIK_PATH -x CLIK_DATA \
            -x CLIK_PLUGIN --mca mpi_yield_when_idle 1 \
            --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
            --bind-to core:overload-allowed --report-bindings \
            --rank-by slot --map-by slot \
            python ./projects/example/EXAMPLE_EMUL_MINIMIZE1.py \
              --root ./projects/example/ \
              --outroot "EXAMPLE_EMUL_MIN1" \
              --nstw 200
  
    - macOS (arm)

          mpirun -n 12 --oversubscribe \
            python ./projects/example/EXAMPLE_EMUL_MINIMIZE1.py \
            --root ./projects/example/ \
            --outroot "EXAMPLE_EMUL_MIN1" \
            --nstw 200
       
  The number of steps per Emcee walker per temperature is $n_{\mathrm{stw}}$,
  and the number of walkers is $n_{\mathrm{w}}=\mathrm{max}(3n_{\mathrm{params}},n_{\mathrm{MPI}})$. The minimum number of total evaluations is then 
  $3n_{\mathrm{params}} \times n_{\mathrm{T}} \times n_{\mathrm{stw}}$, which can be distributed among $n_{\mathrm{MPI}} = 3n_{\mathrm{params}}$ MPI processes for faster results.
  Do maintain $n_{\mathrm{stw}} > 200$ for reliable convergence in LCDM (see plot below).
  The same rule applies to *Profile* and *Scan* codes, as they are all based on the same minimization strategy.

  The script that generated the plot below is provided at `projects/example/scripts/EXAMPLE_MIN_COMPARE_CONV.py`.

  <p align="center">
  <img width="700" height="470" alt="Screenshot 2025-08-04 at 7 05 53 AM" src="https://github.com/user-attachments/assets/a48b267a-beba-4e53-9dbf-e3c5a24daff1" />
  </p>

  Below we show a case with $n_{\mathrm{param}} = 38$ that illustrates the need for performing convergence tests on a case-by-case basis.
  In this example, the total number of evaluations for a reliable minimum is approximately $319,200$ ($`n_{\mathrm{stw}} \sim 700`$), distributed among $n_{\mathrm{MPI}} = 114$ processes for faster results.

  <p align="center">
  <img width="700" height="470" alt="Screenshot 2025-08-13 at 5 29 59 PM" src="https://github.com/user-attachments/assets/c43b8eea-ee2e-443d-a497-cb9b2dae2fc3" />
  </p>

- **Profile**: 

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 21 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          -x PATH -x LD_LIBRARY_PATH -x PYTHONPATH -x CONDA_PREFIX -x ROOTDIR \
          -x OMP_NUM_THREADS -x OMP_PROC_BIND -x OMP_PLACES -x OMP_DYNAMIC \
          -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS -x CLIK_PATH -x CLIK_DATA \
          -x CLIK_PLUGIN --mca mpi_yield_when_idle 1 \
          --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by slot \
          python ./projects/example/EXAMPLE_EMUL_PROFILE1.py \
            --root ./projects/example/ \
            --cov 'chains/EXAMPLE_EMUL_MCMC1.covmat' \
            --outroot "EXAMPLE_EMUL_PROFILE1" \
            --factor 3 --nstw 200 --numpts 10 --profile ns \
            --minfile "./projects/example/chains/EXAMPLE_EMUL_MIN1.txt"

  - macOS (arm)

        mpirun -n 12 --oversubscribe \
          python ./projects/example/EXAMPLE_EMUL_PROFILE1.py \
          --root ./projects/example/ --cov 'chains/EXAMPLE_EMUL_MCMC1.covmat' \
          --outroot "EXAMPLE_EMUL_PROFILE1" \
          --factor 3 --nstw 200 --numpts 10 --profile ns \
          --minfile "./projects/example/chains/EXAMPLE_EMUL_MIN1.txt"
      
    Profile provides the optional argument `minfile`, as it is significantly faster to run the profile script with a previously provided global minimum. 
    The profile also provides the optional argument `cov`. Again, it is considerably more efficient to employ a covariance matrix from a converged chain. 

    The argument `factor` specifies the start and end of the parameter being profiled:

          start value ~ minimum value - factor*np.sqrt(np.diag(cov))
          end   value ~ minimum value + factor*np.sqrt(np.diag(cov))

    We advise $\mathrm{factor} \sim 3$ for parameters that are well constrained by the data when a covariance matrix is provided.
    If `cov` is not supplied, the code estimates one internally from the prior.
    If a parameter is poorly constrained or `cov` is not given, we recommend $\mathrm{factor} \ll 1$.

    The script that generated the plot below is provided at `projects/example/scripts/EXAMPLE_PLOT_PROFILE1.py`.
  
    <p align="center">
    <img width="832.32" height="617.76" alt="Screenshot 2025-08-02 at 8 42 41 PM" src="https://github.com/user-attachments/assets/22182688-2865-4b15-a80b-783ddd21f715" />
    </p>

- **Profile method 2**:

  If the dimensionality of the problem is not large, and the spacing between values of the parameter
  being profiled is small, it can be considerably faster to use a simple scipy `Nelder-Mead`
  to calculate the profile. Here, the `minfile` and `cov` options are mandatory.

    - Linux

          "${CONDA_PREFIX}"/bin/mpirun -n 1 \
            --mca pml ob1 --mca btl vader,tcp,self \
            -x PATH -x LD_LIBRARY_PATH -x PYTHONPATH -x CONDA_PREFIX -x ROOTDIR \
            -x OMP_NUM_THREADS -x OMP_PROC_BIND -x OMP_PLACES -x OMP_DYNAMIC \
            -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS -x CLIK_PATH -x CLIK_DATA \
            -x CLIK_PLUGIN --mca mpi_yield_when_idle 1 \
            --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
            --bind-to core:overload-allowed --report-bindings \
            --rank-by slot --map-by slot \
            python ./projects/example/EXAMPLE_EMUL_PROFILE_SCIPY1.py \
              --root ./projects/example/ --cov 'chains/EXAMPLE_EMUL_MCMC1.covmat' \
              --outroot "EXAMPLE_EMUL_PROFILE1M2" --factor 3 --maxfeval 5000 --numpts 10 \
              --profile ns --minfile "./projects/example/chains/EXAMPLE_EMUL_MIN1.txt"

    - macOS (arm)

          mpirun -n 1 python ./projects/example/EXAMPLE_EMUL_PROFILE_SCIPY1.py \
            --root ./projects/example/ --cov 'chains/EXAMPLE_EMUL_MCMC1.covmat' \
            --outroot "EXAMPLE_EMUL_PROFILE1M2" --factor 3 --maxfeval 5000 --numpts 10 \
            --profile ns --minfile "./projects/example/chains/EXAMPLE_EMUL_MIN1.txt"
    
  The script that generated the plot below is provided at `projects/example/scripts/EXAMPLE_PLOT_PROFILE1_COMP.py`

  <p align="center">
  <img width="832.32" height="617.76" alt="example_profile_comp" src="https://github.com/user-attachments/assets/ba0c0629-bd3b-4274-9f24-9db5929dc35c" />
  </p>

- **Scan**: 

  This profile code has a different MPI strategy. It scans one parameter on the entire prior,
  with each MPI being assigned to one minimization (not an Emcee walker!). This is a strategy when probing 
  beyond-LCDM parameters with oscillatory behavior (e.g., Monodromic Dark Energy).

    - Linux
      
          "${CONDA_PREFIX}"/bin/mpirun -n 90 --oversubscribe \
            --mca pml ob1 --mca btl vader,tcp,self \
            -x PATH -x LD_LIBRARY_PATH -x PYTHONPATH -x CONDA_PREFIX -x ROOTDIR \
            -x OMP_NUM_THREADS -x OMP_PROC_BIND -x OMP_PLACES -x OMP_DYNAMIC \
            -x OPENBLAS_NUM_THREADS -x MKL_NUM_THREADS -x CLIK_PATH -x CLIK_DATA \
            -x CLIK_PLUGIN --mca mpi_yield_when_idle 1 \
            --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
            --bind-to core:overload-allowed --report-bindings \
            --rank-by slot --map-by slot \
              python -m mpi4py.futures ./projects/example/EXAMPLE_EMUL_SCAN1.py \
                --root ./projects/example/ --outroot "EXAMPLE_EMUL_SCAN1" \
                --nstw 200 --profile ns

    - macOS (arm)

          mpirun -n 12 --oversubscribe \
            python -m mpi4py.futures ./projects/example/EXAMPLE_EMUL_SCAN1.py \
            --root ./projects/example/ --outroot "EXAMPLE_EMUL_SCAN1" \
            --nstw 200 --profile ns
      
- **Tension Metrics**

  We provide the Jupyter Notebook and the SLURM script, located at

      projects/example/EXAMPLE_EMUL_MCMC_TENSION_METRICS/EXAMPLE_TENSION_METRICS.ipynb
      projects/example/scripts/EXAMPLE_EMUL_TM.sbatch

  that exemplify how emulators can be used to quickly assess the tension between data sets.
  All Tension metrics were computed using the package `Tensiometer`.

  The plot below, taken from `EXAMPLE_TENSION_METRICS.ipynb`, exemplifies the tension between CMB+BAO and Type Ia SN.

<p align="center">
<img width="790" height="333" alt="Unknown" src="https://github.com/user-attachments/assets/b5ef808e-0efa-4bb9-852a-854f6531e3ed" />
</p>

> [!NOTE]
> What about [CosmoPower](https://alessiospuriomancini.github.io/cosmopower/)? CosmoPower is a collection of popular emulators developed by Prof. Alessio Mancini
> and collaborators. Our Cocoa port relies on the work done by Hidde Jense @HTJense (kudos to his/their work) as well as the Simons Observatory SOLikeT code.
> Even though they are not the AI-powered emulators adopted by Cocoa developers, we do provide limited support for running them.
> To set up and compile Cosmopower and also the corresponding Cobaya Wrapper, comment the following keys before running `setup_cocoa.sh` and `compile_cocoa.sh`.
> 
>     [Adapted from Cocoa/set_installation_options.sh shell script]
>     #export IGNORE_COSMOPOWER_DATA=1  
>     #export IGNORE_COSMOPOWER_CODE=1
>     (...)
>	  export COSMOPOWER_URL="https://github.com/SBU-COSMOLIKE/cosmopower.git"
>	  export COSMOPOWER_GIT_COMMIT="f70fc789426847eed996d707ec67a3a93d74bbc3"
>     (...)
>     # Edit below if you have your own set of CosmoPower Emulators
>     export COSMOPOWER_DATA_URL="https://github.com/cosmopower-organization/jense_2024_emulators.git"
>     export COSMOPOWER_DATA_URL_COMMIT="4317635eed70289ee1ec6b3df828027173071e36"

# Running Hybrid Cosmolike-ML emulators <a name="cobaya_base_code_examples_emul2"></a>

Our main line of research involves emulators that simulate the entire Cosmolike data vectors, and each project (LSST, Roman, DES) contains its own README with emulator examples. The speed of such emulators is incredible, especially when GPUs are available, and our emulators do take advantage of the CPU-GPU integration on Apple MX chips. Measure the emulator/exact runtime ratio with the same likelihood and numerical settings on the target machine.

While the data vector emulators are incredibly fast, there is an intermediate approach that emulates only the Boltzmann outputs (comoving distance, linear and nonlinear matter power spectrum). This hybrid-ML case can offer greater flexibility, especially in the initial phases of a research project, as changes to the modeling of nuisance parameters or to the assumed galaxy distributions do not require retraining of the network. 

Examples in the hybrid case all have the prefix **EXAMPLE_EMUL2** (note the `2`). The required flags on `set_installation_options.sh` are similar to what we showed in the previous emulator section.

Now, users must follow all the steps below.

 **Step :one:**: Activate the private Python environment by sourcing the script `start_cocoa.sh`

    source start_cocoa.sh

 **Step :two:**: Select the number of OpenMP cores.

  - Linux

        export OMP_NUM_THREADS=8; export OMP_PROC_BIND=close; \
        export OMP_PLACES=cores; export OMP_DYNAMIC=FALSE; \
        export OPENBLAS_NUM_THREADS=1; export MKL_NUM_THREADS=1

  - macOS (arm)

        export OMP_NUM_THREADS=8; export OMP_PROC_BIND=disabled; \
        export OMP_PLACES=cores; export OMP_DYNAMIC=FALSE; \
        export OPENBLAS_NUM_THREADS=1; export MKL_NUM_THREADS=1
  
 **Step :three:**: Remove GPU (idea is to run emulators on the CPU!)
  
  - Linux
  
        export CUDA_VISIBLE_DEVICES=""

 **Step :four:** Run `cobaya-run` on the first emulator example, following the commands below (here we only provide lsst_y1 examples).

- **One model evaluation**:

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 1 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
           --bind-to core:overload-allowed --report-bindings \
           --rank-by slot --map-by numa:pe=${OMP_NUM_THREADS} \
           cobaya-run ./projects/lsst_y1/EXAMPLE_EMUL2_EVALUATE1.yaml -f

  - macOS (arm)

        mpirun -n 1 --oversubscribe \
          cobaya-run ./projects/lsst_y1/EXAMPLE_EMUL2_EVALUATE1.yaml -f
    
- **MCMC (Metropolis-Hastings Algorithm)**:

  - Linux

        "${CONDA_PREFIX}"/bin/mpirun -n 4 --oversubscribe \
          --mca pml ob1 --mca btl vader,tcp,self \
          --bind-to core:overload-allowed --report-bindings \
          --rank-by slot --map-by numa:pe=${OMP_NUM_THREADS} \
          cobaya-run ./projects/lsst_y1/mcmc/EXAMPLE_EMUL2_MCMC1.yaml -r

  - macOS (arm)

        mpirun -n 4 --oversubscribe \
          cobaya-run ./projects/lsst_y1/mcmc/EXAMPLE_EMUL2_MCMC1.yaml -r
    
Details on the matter power spectrum emulator designs will be presented in the emulators_code repository. Basically, we apply standard neural network techniques to generalize the *syren-new* Eq. 6 of [arXiv:2410.14623](https://arxiv.org/abs/2410.14623) formula for the linear power spectrum (w0waCDM with a fixed neutrino mass of $0.06$ eV) to new models, extended ranges, or higher precision. Similarly, we use networks to generalize the *syren-Halofit* LCDM nonlinear boost fit (Eq. 11 of [arXiv:2402.17492](https://arxiv.org/abs/2402.17492)).

> [!NOTE] 
> Users can decide not to correct the *syren-new* formula for the linear power spectrum (flag in the YAML). Although we have not conducted extensive studies of the caveats of the syren-new approximation, it appears sufficient for w0waCDM forecasts when combined with the Euclid Emulator to compute the nonlinear boost.
>
> For back-of-the-envelope LCDM calculations (e.g., to test cosmolike features), users can also choose not to correct the *syren-Halofit* formula for the LCDM nonlinear boost (see figure below). In this case, the overhead on top of cosmolike computations is minimal, at the order of $0.01$ seconds on a macOS M2Pro laptop. 
>
> <p align="center">
>  <span style="display:flex; justify-content:center; gap:16px; flex-wrap:wrap;">
>    <img width="450" alt="compare_emul_hemul" src="https://github.com/user-attachments/assets/7ada9b3b-db01-499f-8170-a2db5ef90636" />
>    <img width="450" alt="Screenshot 2026-01-06 at 2 13 06 AM" src="https://github.com/user-attachments/assets/d19f0900-cebc-41ca-9028-1d4e0bd40cc9" />
>  </span>
> </p>

# CoCoA performance · v5.11 and the v6.0 candidate <a name="performance"></a>

**Intel Xeon 6527P** · 1 socket · 24 physical cores · 48 hardware threads · Ubuntu 24.04.5 LTS

Each CoCoA time is the mean of ten evaluations after two warmups, with
eight OpenMP threads on eight physical cores and one BLAS thread.
Speedup is the ratio of v5.11 to v6.0 runtime, calculated before rounding.

| Workload | Survey | Observable | IA or matrix size | v5.11 (s) | v6.0 (s) | Speedup | CCL / TJPCov |
|---|---|---|---|---:|---:|---:|---:|
| 2PCF | LSST Y1 | 3×2pt | TATT · EMUL2 | 0.082 | 0.060 | **1.4×** | 15.4 s |
| 2PCF | Roman Real | 3×2pt | TATT · EMUL2 | 0.106 | 0.071 | **1.5×** | 27.8 s |
| 2PCF | Roman Fourier | 3×2pt | TATT · EMUL2 | 0.182 | 0.118 | **1.5×** | 4.3 s |
| 2PCF | DES Y3 | 3×2pt | TATT · EMUL2 | 0.083 | 0.053 | **1.6×** | 6.4 s |
| 2PCF | DES × Planck | Optical 3×2pt | TATT · EMUL2 | 0.087 | 0.052 | **1.7×** | 6.0 s |
| 2PCF | DES × Planck | 6×2pt with CMB | TATT · EMUL2 | 0.091 | 0.054 | **1.7×** |  |
| 3PCF | DES Y3 | ξ± + aperture mass | NLA | — | 0.438 | — |  |
| 3PCF | DES Y3 | ξ± + aperture mass | TATT | — | 0.703 | — |  |
| Covariance | LSST Y1 | 3×2pt | 1,560 × 1,560 | 37.2 | 6.8 | **5.5×** |  |
| Covariance | Roman Real | 3×2pt | 2,115 × 2,115 | 51.0 | 6.7 | **7.6×** |  |
| Covariance | Roman Fourier | 3×2pt | 1,485 × 1,485 | 15.8 | 3.3 | **4.8×** | ≈48 h |
| Covariance | DES Y3 | 3×2pt | 900 × 900 | 32.6 | 5.2 | **6.3×** |  |
| Covariance | DES × Planck | Optical 3×2pt | 1,500 × 1,500 | 36.0 | 5.7 | **6.3×** |  |
| Covariance | DES Cluster | 4×2pt + N | 1,872 × 1,872 | 88.6 | 14.3 | **6.2×** |  |
| Covariance | DES Cluster | 6×2pt + N | 2,812 × 2,812 | 92.4 | 15.0 | **6.2×** |  |

Both CoCoA 2PCF columns use TATT with EMUL2 inputs. Times exclude CAMB
and EMUL2 calculations. DES 3PCF includes BiHalofit. The speedups compare
release workflows with different numerical settings.

CoCoA covariance times exclude initialization. The DES × Planck covariance
covers optical probes only. DES Cluster 4×2pt + N selects rows from
the full 6×2pt + N covariance.

The [CCL timings](https://github.com/vivianmiranda/CCL-benchmark#five-surveys)
come from a separate comparison with identical CAMB inputs for both codes.
Use those paired times for CCL / CoCoA ratios. The accuracy check requires
Δχ² < 0.2 for all twelve predictions per survey, including both warmups.

Roman Fourier evaluates the FKEM shear correction at the integer
neighbors of each low band center. Every masked prediction matches
the dense calculation bit for bit.

Real-space CCL timings include cubic interpolation of signed spectra
in ln ℓ and full-sky bin averaging. FKEM keeps every low multipole.
Each row uses the fastest of 64, 128 and 256 high-ℓ nodes passing
Δχ² < 0.2 against both CoCoA and dense CCL at all 12 points.
Dense times serve only as controls.
Selected grids include LSST Y1 (64), Roman Real (64), DES Y3 (64), DES × Planck (64).

The Roman Fourier TJPCov time is an
[estimate](https://github.com/vivianmiranda/tjcovbenchmark#roman-fourier)
for one process with eight OpenMP threads. It scales up 34 timed blocks
out of 4,950 for each of the Gaussian, SSC and cNG terms, and includes
TJPCov's setup and first block. The codes differ in projection, band
weighting and halo models, so the two times are not a speed ratio.

An empty comparison cell means no qualifying result is available.

# Credits <a name="appendix_proper_credits"></a>

- **Acknowledgments**:

  The entire CoCoA team is deeply grateful to everyone who has contributed to the development of our code.

  **Special Thanks to:**

  - Profs. Tim Eifler and Elisabeth Krause for their support of this idea since its inception in 2018 and all Cosmolike-related development.
  - Profs. Antony Lewis and Jesús Torrado for helping me understand Cobaya since its early days in 2019.
  - Jonathan Gordon, Joshua Kable, João Rebouças, Evan Saraivanov, Diogo Souza, Jiachuan Xu, Yijie Zhu, and KunHao Zhong for working on CoCoA on many fruitful projects at Stony Brook Univ. and the Univ. of Arizona.
  - Evan Saraivanov, Yijie Zhu, and KunHao Zhong for developing the emulator interface within the CoCoA framework (and training emulators).
  - Victoria Loyd for developing the hybrid-emulator interface within the CoCoA framework (and training emulators).
  - Haley Bowden, Kali Cao, Nihar Dalal, Yu-Hsiu Huang, Niko, Junzhou Zhang, and members of the Roman HLIS Cosmology PIT for all Roman-specific development and testing.

The following is not an exhaustive list of the codes we use/download/adopt

- [Cobaya](https://github.com/CobayaSampler) is a framework developed by Dr. Jesus Torrado and Prof. Antony Lewis
- [Cosmolike](https://github.com/CosmoLike) is a framework developed by Prof. Elisabeth Krause and Prof. Tim Eifler
- [CAMB](https://github.com/cmbant/CAMB) is a Boltzmann code developed by Prof. Antony Lewis
- [CLASS](https://github.com/lesgourg/class_public) is a Boltzmann code developed by Prof. Julien Lesgourgues and Dr. Thomas Tram
- [Polychord](https://github.com/PolyChord/PolyChordLite) is a sampler code developed by Dr. Will Handley, Prof. Lasenby, and Prof. M. Hobson
- [CLIK](https://github.com/benabed/clik) is the likelihood code used to analyze Planck and SPT data, maintained by Prof. Karim Benabed
- [SPT](https://github.com/SouthPoleTelescope/spt3g_y1_dist) is the official likelihood of the South Pole Telescope 3G Year 1
- [MFLike](https://github.com/simonsobs/LAT_MFLike) is the official likelihood of the Simons Observatory
- [ACTLensing](https://github.com/ACTCollaboration/act_dr6_lenslike) is the official lensing likelihood of the ACT collaboration, developed by Prof. Mathew Madhavacheril
- [HiLLiPoP CMB likelihood](https://github.com/planck-npipe/hillipop.git) is a multifrequency CMB likelihood for Planck data.
- [Lollipop CMB likelihood](https://github.com/planck-npipe/lollipop.git) is a Planck low-l polarization likelihood.
  
Following best practices, Cocoa scripts download most external modules from their original repositories. Although our repository includes a few likelihoods in compressed xz file format, we do not want to discourage users from cloning code and data from their original repositories.  The work of those authors is extraordinary, and users **must cite them** appropriately.

# Appendices about Conda <a name="appendix_conda"></a>

## :interrobang: FAQ: How can users install Conda? <a name="overview_miniforge"></a>

**Step :one:**: Download and run the Miniforge installation script. 

    export CONDA_DIR="/gpfs/home/XXX/miniforge" # replace this string!

and

    mkdir "${CONDA_DIR:?}"

and

    curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"

and

    /bin/bash Miniforge3-$(uname)-$(uname -m).sh -f -b -p "${CONDA_DIR:?}"

and

    /bin/bash 

**Step :two:**: After installation, users must source the conda configuration file, as shown below:

    source $CONDA_DIR/etc/profile.d/conda.sh \
          && conda config --set auto_update_conda false \
          && conda config --set show_channel_urls true \
          && conda config --set auto_activate_base false \
          && conda config --prepend channels conda-forge \
          && conda config --add allowlist_channels conda-forge \
          && conda config --set channel_priority strict \
          && conda init bash

**Step :three:**: After running this command, you will see a message in the terminal that ends with the statement *For changes to take effect, close and re-open your current shell*. Then, type

    source ~/.bashrc

After that, the `conda` command will be available.

## :interrobang: FAQ: How can users install the Cocoa Conda environment via conda-lock? <a name="install_conda_env_condalock"></a>

We advise users to maintain *exact reproducibility* (across time) of the Cocoa conda environment by installing it via `conda-lock`, following the slightly more convoluted instructions below.

**Step :one:** Install the package `conda-lock` in a private conda environment to avoid conflicts.
 
     conda create -n lockenv -c conda-forge python=3.11 conda-lock=2.* wget

and
 
     conda activate lockenv

**Step :two:** Download the appropriate conda-lock compatible `yml` file. Replace the tag `v5.10` in the URL with the Cocoa version that will be cloned (tags older than `v4.11.4` carry the `cocoapy310` prefix).

   - Linux
  
         wget https://raw.githubusercontent.com/SBU-COSMOLIKE/cocoa/refs/tags/v5.10/cocoapy311-linux.yml

   - macOS (arm)
     
         wget https://raw.githubusercontent.com/SBU-COSMOLIKE/cocoa/refs/tags/v5.10/cocoapy311-osxarm.yml

**Step :three:** Create the conda environment

   - Linux
     
         conda-lock install -n cocoa cocoapy311-linux.yml

   - macOS (arm)

         conda-lock install -n cocoa cocoapy311-osxarm.yml   

  and activate it

     conda activate cocoa

## :interrobang: FAQ: How can users deal with Conda conflicts (macOS): a possible solution <a name="macos_solve_conda_conficts"></a>

During the Arizona Winter School (January 2026), we noted that some students with macOS struggled to get Conda to work (conflicts). If this is the case for you, try the steps below instead

**Step :one:** Create a new base environment, as your base may have legacy packages that can create incompatibilities (note: slightly modified conda command)
 
     conda create --solver=libmamba --strict-channel-priority --override-channels -c conda-forge --name base2

and

     conda activate base2

**Step :two:** Now install wget and download a looser version of the yml file (note here slightly modified conda command). Replace the tag `v5.10` in the URL with the Cocoa version that will be cloned (tags older than `v4.11.4` carry the `cocoapy310` prefix).

     conda install -y wget --solver=libmamba --strict-channel-priority --override-channels -c conda-forge

and

     wget https://raw.githubusercontent.com/SBU-COSMOLIKE/cocoa/refs/tags/v5.10/cocoapy311-osxarm-loose.yml

**Step :three:** Create the cocoa conda env using a looser yml (note: slightly modified conda command)

    conda env create --solver=libmamba --name cocoa -f cocoapy311-osxarm-loose.yml

# Appendices about Git <a name="appendix_git"></a>

## :interrobang: FAQ: How can developers develop from a Git tag? <a name="dev_from_tag"></a>

A useful Git hack concerns developing Cocoa from a Git tag. 

Git tags set milestones in our development, so they serve as good starting points for coding new features or implementing bug fixes.
When you check out a tag, Git places you in a detached `HEAD` state. So, before making further commits, you must create a local branch from that tag.

**Step :one: (optional)** If the repository was cloned with the `https` URL, switch `origin` to the SSH-based URL address (assuming your public key is already registered on GitHub)

    git remote set-url origin git@github.com:SBU-COSMOLIKE/cocoa.git # that would allow users to push without typing a password

> [!TIP]
> This step covers the Cocoa repository itself. For the Cosmolike/Emulator repositories, set `SWITCH_TO_DEV_MODE=1` on `set_installation_options.sh` *before* `setup_cocoa.sh`, and they are cloned via SSH from the start (see [FAQ: How can users install Cosmolike projects?](#appendix_compile_cosmolike_separately)).

**Step :two: (optional)** check the names of remote branches so you can create a unique branch name from the checked-out tag

    git remote set-branches origin '*'

and

    git fetch origin -v

This will display all remote branches in the terminal. The output will resemble the following snippet

    [Adapted from the terminal output of git fetch origin -v] 
    (...)
    From https://github.com/SBU-COSMOLIKE/cocoa
     = [up to date]        CMB_bp        -> origin/CMB_bp
     = [up to date]        cocoa_emu     -> origin/cocoa_emu
     = [up to date]        demu          -> origin/demu
     = [up to date]        dev           -> origin/dev
    
**Step :three:** Create a new local working branch from the checked-out tag:

    git switch -c xyzlocdev

Choose a unique name that does not already exist as a branch in the remote repository. 
A practical convention is to use your initial, followed by suffix such as `locdev`.

Now, all subsequent commits will be associated with the xyzlocdev local branch. 

**Step :four:** The developer has two options at the end of development. They can **either**

  - Create a new remote branch

        git push origin xyzlocdev # run on the xyzlocdev branch

  - Fetch and download the already existing remote `xyzdev` branch, which will later absorb the changes made on `xyzlocdev`

        git switch -c xyzdev origin/xyzdev # run on the xyzlocdev branch

    Then, squash-merge the changes made on `xyzlocdev`.

        git merge --squash xyzlocdev # run on the xyzdev branch

    If this merge does not create any merge conflicts, then type

        git push origin xyzdev # run on the xyzdev branch
               
## :interrobang: FAQ: How can developers push changes to the Cocoa main branch? <a name="push_main"></a>

The `main` branch is protected: *a commit in the main branch should contain an atomic change that takes code from one working state to another working state with meaningful and well-tested improvements*. Therefore, developers should propose changes to the `main` branch in larger chunks (*via squash commits*), as shown below.

> [!NOTE]
> In a developer branch, users are encouraged to make small commits so that work can be tracked easily. Our policy regarding squash atomic changes only applies to the main branch.

- :interrobang: **How to apply squash commits?**
  
**Step :one:**: create a development branch. Do not call the development branch `dev`, as `dev` is reserved for work done by the leading Cocoa developers. For concreteness, let's name the new branch `xyzdev`

   
    git switch -c xyzdev  # run on the main branch

> [!TIP]
> The use of developers' initials followed by `dev` helps make the branch easily identifiable.

> [!TIP]
> If the branch `xyzdev` already exists, use the `git switch` command without the `-c` flag. 

**Step :two:**: develop the proposed changes. We advise developers to commit frequently. In your branch, a commit does not need to be atomic, i.e., changing the code from one working state to another well-tested and meaningful working state. Developers can push to the server via the command.

    git push -u origin xyzdev   # run on the xyzdev branch

**Step :three:**: Once the developers have created an atomic, meaningful, and well-tested improvement to Cocoa, the developer needs to merge any subsequent changes made in `main`.

    git merge main   # run on the xyzdev branch

This step may create conflicts that must be addressed before step four. 

**Step :four:**: Once the developers have merged recent changes made on the `main` branch, they must push to the main branch the modifications made on the `xyzdev` branch by first **squashing all your changes into a single commit**, as shown below

    git switch main  # run on the xyzdev branch

and

    git merge --squash xyzdev   # run on the main branch

and

    git commit -m "merge xyzdev branch"  # run on the main branch

and

    git push origin main  # run on the main branch

**Step :five:**: after the squash commit lands on `main`, retire the development branch and recreate it fresh. The squash created a brand-new commit on `main`, so the individual commits of `xyzdev` are not part of `main`'s history: git sees the same changes twice, and the merge of Step :three: on the next development cycle would report conflicts on work that `main` already accepted. Deleting the branch and recreating it from the updated `main` avoids this without any force push.

    git branch -D xyzdev   # run on the main branch

and

    git switch -c xyzdev   # run on the main branch

> [!NOTE]
> The capital `-D` (force) flag is required because, due to the squash merge, git cannot detect that the branch was merged, so the lowercase `-d` would refuse to delete it.

> [!Warning]
> If the old `xyzdev` still exists on the server, delete it there before pushing the recreated branch — on the GitHub branches page, or with `git push origin --delete xyzdev`. Never force-push over a stale branch.

# Appendices about Cocoa run <a name="appendix_cocoa_run"></a>

## :interrobang: FAQ: How can users debug Cocoa Installation? Suggested steps <a name="running_wrong"></a>

**Step :one:**: define the `COCOA_OUTPUT_VERBOSE` and `COSMOLIKE_DEBUG_MODE` flags on `set_installation_options.sh` to obtain more detailed output, as shown below (for even more output, define `COCOA_OUTPUT_DEBUG` as well)
  
      [Adapted from Cocoa/set_installation_options.sh shell script] 
      # ------------------------------------------------------------------------------
      # VERBOSE AS DEBUG TOOL --------------------------------------------------------
      # ------------------------------------------------------------------------------
      export COCOA_OUTPUT_VERBOSE=1
      #export COCOA_OUTPUT_DEBUG=1 # turn on bash strict mode (set -exo pipefail) on  
                                   # installation_scripts/setup_*.sh and installation_scripts/compile_*.sh
      # ------------------------------------------------------------------------------
      # If set, COSMOLIKE will compile with DEBUG flags ------------------------------
      # ------------------------------------------------------------------------------
      export COSMOLIKE_DEBUG_MODE=1
      (...)

**Step :two:**: restart the Cocoa private environment by rerunning `source start_cocoa.sh` (every time users edit `set_installation_options.sh`, they must reload the `(.local)` environment by rerunning `start_cocoa.sh`).

**Step :three:**:  rerun `setup_cocoa.sh` and `compile_cocoa.sh`.

## :interrobang: FAQ: How can users compile a single external module (not involving Cosmolike)? <a name="appendix_compile_separately"></a>

To download and compile only a single module (e.g., `CAMB`), users must run the associated bash scripts in `Cocoa/installation_scripts/` directly (e.g., `setup_camb.sh` and `compile_camb.sh`).  

Users must also ensure the appropriate keys in `set_installation_options.sh` are unset, as shown below.

     [Adapted from Cocoa/set_installation_options.sh shell script]
     # ------------------------------------------------------------------------------
     # The flags below allow users to skip downloading specific datasets ------------
     # ------------------------------------------------------------------------------
     #export IGNORE_ACTDR6_DATA=1                  # ACT-DR6 likelihood data
     (...)
     #export IGNORE_SIMONS_OBSERVATORY_CMB_DATA=1  # SO likelihood data
     (...)
     # ------------------------------------------------------------------------------
     # The keys below control which packages will be installed and compiled 
     # ------------------------------------------------------------------------------
     #export IGNORE_SIMONS_OBSERVATORY_LIKELIHOOD_CODE=1     # SO likelihood code
     (...)
     #export IGNORE_ACTDR6_CODE=1                            # ACT-DR6 likelihood code

Whenever users edit `set_installation_options.sh`, they must reload the Cocoa private environment (.local) by sourcing `start_cocoa.sh` (even if (.local) is already active). To do that, follow the commands below.

     cd ./cocoa/Cocoa

and

     source start_cocoa.sh # even if (.local) is already active, users must run start_cocoa.sh again to update bash environment values

Similar to `setup_cocoa.sh` and `compile_cocoa.sh`, each package contains its own `setup` script that downloads it from the internet and `compile` scripts that compile it. For example, the `ACT-DR6` likelihood code can be downloaded and installed via the bash commands
 
     source ./installation_scripts/setup_act_dr6.sh                # download likelihood code

and

     source ./installation_scripts/compile_act_dr6.sh              # compile likelihood code

In addition to `setup` and `compile` scripts, Cocoa contains `unxv` scripts that download large data sets. For instance, to download the ACT-DR6 data, users must source the script

     source ./installation_scripts/unxv_act_dr6.sh                 # download and unpack likelihood data

## :interrobang: FAQ: How can users install Cosmolike projects?  <a name="appendix_compile_cosmolike_separately"></a>

The script `set_installation_options.sh` selects which Cosmolike projects
are installed. A commented `IGNORE_*_CODE` key enables a project. An active
key skips it.

     [Adapted from Cocoa/set_installation_options.sh shell script]
     #export IGNORE_COSMOLIKE_LSST_Y1_CODE=1
     #export IGNORE_COSMOLIKE_DES_3PCF_CODE=1
     #export IGNORE_COSMOLIKE_DES_Y3_CODE=1
     #export IGNORE_COSMOLIKE_DESXPLANCK_CODE=1
     #export IGNORE_COSMOLIKE_ROMAN_FOURIER_CODE=1
     #export IGNORE_COSMOLIKE_ROMAN_REAL_CODE=1
     # WARNING: des_y6 is not production ready.
     #export IGNORE_COSMOLIKE_DES_Y6_CODE=1
     (...)
     # Private CosmoLike projects
     #export IGNORE_COSMOLIKE_LSSTY1XDESI_CODE=1
     #export IGNORE_COSMOLIKE_ROMAN_KL_CODE=1
     # Generic project for testing CosmoLike cluster code.
     # DES cluster data are maintained in the DES Y6 project.
     #export IGNORE_COSMOLIKE_DES_CLUSTER_CODE=1
     (...)
     export ROMAN_REAL_URL="https://github.com/SBU-COSMOLIKE/cocoa_roman_real.git"
     export ROMAN_REAL_NAME="roman_real"
     export ROMAN_REAL_GIT_BRANCH="lowrank_fftlog"

The script lists private repositories and their revisions under
`# URL of private projects below`. To select another revision, set one of
the project's `GIT_COMMIT`, `GIT_BRANCH`, or `GIT_TAG` keys. Cocoa checks them
in that order.

Covariance generation is a separate build option, enabled for the registered projects by default. To skip it for Roman real, uncomment
`export IGNORE_COSMOLIKE_ROMAN_REAL_COVARIANCE=1`, reload `start_cocoa.sh`
and recompile that project. See its
covariance guide (the roman_real project's README, section "Computing covariances")
for the production CLI and notebook examples.

> [!NOTE]
> The https URLs are the right choice for almost all users. Developers with write
> access to the Cosmolike/Emulator repositories can clone them via SSH keys instead
> by setting the key below on `set_installation_options.sh`.
>
>     [Adapted from Cocoa/set_installation_options.sh shell script]
>     # ------------------------------------------------------------------------------
>     # If set, clone Cosmolike/Emulator repos via SSH (developers with write access)
>     # ------------------------------------------------------------------------------
>     #export SWITCH_TO_DEV_MODE=1

Once more, anytime `set_installation_options.sh` is modified, we need to reload `(.local)` by rerunning `start_cocoa.sh`. Then, run the following commands:

      cd ./cocoa/Cocoa

and

      source start_cocoa.sh # even if (.local) is already active, users must run start_cocoa.sh again to update bash environment values
      
Now, to download and compile the enabled Cosmolike projects, type
 
      source ./installation_scripts/setup_cosmolike_projects.sh   # download enabled cosmolike projects

and

      source ./installation_scripts/compile_all_projects.sh       # compile enabled cosmolike projects

> [!NOTE]
> In case users need to rerun `setup_cocoa.sh` (or `setup_cosmolike_projects.sh`) , Cocoa will not download previously installed cosmolike projects (this avoids loss of uncommitted work), unless the following key is set on `set_installation_options.sh`
>
>     #export OVERWRITE_EXISTING_COSMOLIKE_CODE=1 # dangerous (possible loss of uncommitted work)

In case users only want to compile a single Cosmolike project (let's say the `roman_real` project)

      source ./projects/roman_real/scripts/compile_roman_real.sh
     
## :interrobang: FAQ: How can users run Cocoa with Docker? <a name="appendix_jupyter_whovian"></a>

We provide the Docker image [whovian-cocoa](https://hub.docker.com/r/vivianmiranda/whovian-cocoa) to facilitate installing Cocoa on Windows and macOS. This appendix assumes that users have already installed the Docker Engine on their local PC. For instructions on installing the Docker Engine on specific operating systems, refer to [Docker's official documentation](https://docs.docker.com/engine/install/). 

 **Step :one:**: Create a folder and go to the location on the host computer where you want to provide access to the Docker container, as shown below. 

     mkdir -p cocoa_docker
     cd ./cocoa_docker

 **Step :two:**: Download the Docker image *whovian-cocoa*, name the associated container `cocoa2025` (flag `--name cocoa2025` in the command below), and run the container for the first time, type:

    docker run --platform linux/amd64 --hostname cocoa --name cocoa2025 -it -p 8888:8888 -v $(pwd):/home/whovian/host/ -v ~/.ssh:/home/whovian/.ssh:ro vivianmiranda/whovian-cocoa:thin

> [!Warning] 
> There is a weird bug on macOS that Matplotlib does not work unless you add the flags `-e EXPERIMENTAL_DOCKER_DESKTOP_FORCE_QEMU=1 -e PYTHONUNBUFFERED=1` 
>  right after `docker run --platform linux/amd64`
>  

This is a large image, approximately 13GB, as it already contains the conda cocoa environment. Users can now proceed to the [Installation and Compilation of external modules](#cobaya_base_code) section to continue the installation. 

> [!TIP]
> Once installation is complete, the user must learn how to **start** and **exit** the Docker container. Assuming the user maintained the container name `cocoa2025` set on the flag `--name cocoa2025`, type:
>    
>      docker start -ai cocoa2025
>
>  to restart the container.

> [!TIP]
> To run Jupyter Notebooks within the *whovian-cocoa* Docker container installed on a local machine, type the following command:
>
>      jupyter notebook --no-browser --port=8888
>
> The terminal will show a message similar to the following template:
>
>      [... NotebookApp] Writing notebook server cookie secret to /home/whovian/.local/share/jupyter/runtime/notebook_cookie_secret
>      [... NotebookApp] WARNING: The notebook server is listening on all IP addresses and not using encryption. This is not recommended.
>      [... NotebookApp] Serving notebooks from local directory: /home/whovian/host
>      [... NotebookApp] Jupyter Notebook 6.1.1 is running at:
>      [... NotebookApp] http://f0a13949f6b5:8888/?token=XXX
>      [... NotebookApp] or http://127.0.0.1:8888/?token=XXX
>      [... NotebookApp] Use Control-C to stop this server and shut down all kernels (twice to skip confirmation).
>
> Now go to the local internet browser and type `http://127.0.0.1:8888/?token=XXX`, where XXX is the previously saved token displayed on the line
> 
>     [... NotebookApp] or http://127.0.0.1:8888/?token=XXX  
      
> [!TIP]
> To run the Jupyter Notebook on the *whovian-cocoa* Docker container installed on a remote server, adjust the command below
>
>     ssh your_username@your_server.com -L 8888:localhost:8888
>
> before typing `http://127.0.0.1:8888/?token=XXX` on the local desktop/laptop. This will bind the server port `8888` to the local port `8888`.
> 
>     [... NotebookApp] or http://127.0.0.1:8888/?token=XXX  

> [!TIP]
> To delete a particular container, assuming the container name `cocoa2025`, type
>
>      docker rm -f cocoa2025
>

> [!Tip]
> The flag `-v $(pwd):/home/whovian/host/` in the `docker run` command ensures that files in the host computer located within the folder where the Docker container was initialized are accessible inside the container.

> [!Warning]
> Do not allow the Docker container to have system-wide access to your files. Accidents happen, especially when dealing with dangerous bash commands such as `rm` (deletion).

> [!NOTE]
> The recipe of the *whovian-cocoa* image is maintained at `cocoa_installation_libraries/docker/`.
> To rebuild and publish the image (developers only), type
>
>     cd ./cocoa/cocoa_installation_libraries/docker
>
> and
>
>     docker build . --platform linux/amd64 --build-arg COCOA_TAG=v5.10 -t vivianmiranda/whovian-cocoa # replace the tag with the Cocoa version whose yml seeds the conda env
>
> and
>
>     docker push vivianmiranda/whovian-cocoa
>
> To publish the `:thin` variant, run the container, install and compile Cocoa inside it, and type
>
>     docker commit <containerid> vivianmiranda/whovian-cocoa:thin # docker ps -a shows the container id
>
> and
>
>     docker push vivianmiranda/whovian-cocoa:thin

## :interrobang: FAQ: How can users set the appropriate environment for ML? <a name="ml_emulators"></a>

By default, Cocoa installs several machine-learning-related libraries via pip; the keys below control this installation. To skip the GPU-based ML libraries, uncomment `IGNORE_EMULATOR_GPU_PIP_PACKAGES`. GPU users must also select the CUDA generation that matches their hardware.

    [Adapted from Cocoa/set_installation_options.sh shell script] 
    # ------------------------------------------------------------------------------
    # If not set, setup_pip_core_packages.sh will install several ML packages ------------
    # ------------------------------------------------------------------------------
    #export IGNORE_EMULATOR_GPU_PIP_PACKAGES=1
    # New GPUs require cuda 13 / Old GPUs may still require cuda 11.8 --------------
    #export ML_BLEEDING_EDGE_LIBS=1
    #export ML_LEGACY_LIBS=1
    (...)

If users have already run `setup_cocoa.sh` prior to commenting these flags, run the command.

    source start_cocoa.sh # even if (.local) is already active, users must run start_cocoa.sh again to update bash environment values

and

    source ./installation_scripts/setup_pip_core_packages.sh


# Additional Appendices <a name="appendix_additional"></a>

## :interrobang: FAQ: Note on Planck-2018 low-ell SimAll EE and Gibbs TT likelihoods <a name="planck2018lowell"></a>

Cocoa does not adopt Cobaya's Python reimplementation of SimAll EE and Gibbs TT likelihoods. Therefore, we patch the files. 

    cobaya/cobaya/likelihoods/planck_2018_lowl/TT.py
    cobaya/cobaya/likelihoods/planck_2018_lowl/EE.py

to call the original Planck-2018 Clik likelihoods, as shown below.

    [Adapted from Cocoa/cobaya/cobaya/likelihoods/planck_2018_lowl/TT.py]
    from cobaya.likelihoods.base_classes import Planck2018Clik

    #COCOA BEGINS
    #class TT_clik(Planck2018Clik):
    class TT(Planck2018Clik):
    #COCOA ENDS
        r"""
        Low-$\ell$ temperature-only likelihood of Planck's 2018 data release
        """
        pass

and

    [Adapted from Cocoa/cobaya/cobaya/likelihoods/planck_2018_lowl/EE.py]
    from cobaya.likelihoods.base_classes import Planck2018Clik

    #COCOA BEGINS
    #class EE_clik(Planck2018Clik):
    class EE(Planck2018Clik):
    #COCOA ENDS
        r"""
        Low-$\ell$ EE likelihood of Planck's 2018 data release
        """

This ensures backward consistency in our code, as `TT.py` and `EE.py` used to point to Planck-2018 Clik before Cobaya's authors moved them to `EE_clik.py` and `TT_clik.py`. 

### Retrying Git downloads <a name="retrying_git_downloads"></a>

The standalone setup scripts retry failed Git clones and fetches. In
`Cocoa/set_installation_options.sh`, the defaults are:

```bash
export GIT_NETWORK_MAX_ATTEMPTS=10
```

```bash
export GIT_NETWORK_RETRY_DELAY=5
```

These mean ten total attempts, with five seconds between failures and no
wait after the final attempt. Each script contains its own commented retry
loop. A failed clone is discarded from its temporary directory; an existing
checkout is never deleted by the retry loop. Checkout errors fail immediately.

Rerunning setup completes revision selection even when the clone already
exists. A requested commit or tag already available locally needs no fetch;
missing revisions trigger a fetch with the same retry limits. Existing local
branches are kept, including local commits: setup does not update them to the
latest remote tip. Use Git explicitly when you want to update a branch.
Packages that intentionally discard `.git` after extracting their source
keep that archive behavior. Cocoa cleanup unsets both retry keys.
