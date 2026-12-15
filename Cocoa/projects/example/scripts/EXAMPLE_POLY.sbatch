#!/bin/bash

#SBATCH --job-name=POLY
#SBATCH --output=POLY-%A-%a.out
#SBATCH --nodes=4
#SBATCH --ntasks=64
#SBATCH --ntasks-per-node=16
#SBATCH --ntasks-per-socket=8 
#SBATCH --cpus-per-task=6  
#SBATCH --time=110:00:00
#SBATCH --partition=high_priority
#SBATCH --qos=user_qos_timeifler
#SBATCH --account=timeifler
#SBATCH --exclusive

echo Running on host `hostname`
echo Time is `date`
echo Directory is `pwd`
echo Slurm job NAME is $SLURM_JOB_NAME
echo Slurm job ID is $SLURM_JOBID
echo Number of task is $SLURM_NTASKS
echo Number of cpus per task is $SLURM_CPUS_PER_TASK

cd "${SLURM_SUBMIT_DIR:?}" || exit 1
if [ -z "${ROOTDIR:-}" ]; then
  sleep "$((5 + ${SLURM_ARRAY_TASK_ID:-0} * 10))" || exit 1
  source ~/.bashrc || exit 1
  if [ -z "${ROOTDIR:-}" ]; then
    conda activate cocoa || exit 1
  fi
fi
if [ -n "${ROOTDIR:-}" ]; then
  source "${ROOTDIR:?}/installation_scripts/flags_derived.sh" --functions-only || exit 1
else
  source start_cocoa.sh || exit 1
fi

export OMP_PROC_BIND=close
if [ -n "$SLURM_CPUS_PER_TASK" ]; then
  export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
else
  export OMP_NUM_THREADS=1
fi

ulimit -u 2000000 # require line when nmpi is high
# Clear inherited inclusion settings before the explicit exclusion below.
# This list was tested at UofA; adapt interface names for other clusters.
unset OMPI_MCA_btl_tcp_if_include

mpirun -n ${SLURM_NTASKS} --oversubscribe \
  --mca pml ob1 --mca btl vader,tcp,self \
  --mca btl_tcp_if_exclude lo,docker0,virbr0,ib0,eno1,enp1s0f0np0 \
  --bind-to core:overload-allowed --mca mpi_yield_when_idle 1 \
  --rank-by slot --map-by numa:pe=${OMP_NUM_THREADS} \
  cobaya-run ./projects/example/EXAMPLE_POLY${SLURM_ARRAY_TASK_ID}.yaml -r