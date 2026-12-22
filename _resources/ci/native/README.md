# Native 10.5 / 10.6 build validation

`macos-legacy-builds.yml` inventories the checkout and attempts source builds
on real 10.5 and 10.6 systems. The default architecture is PowerPC for both
targets. Set a target's `ARCH` variable to `intel` to use an Intel builder.
The Actions runner is a modern Linux controller; it invokes the legacy Macs
over SSH rather than trying to run Actions or Node.js on those systems.

## Coverage

The default `all` selection covers every tracked `category/port/Portfile` in
this repository. Each target generates its own PortIndex, including subports.
Every indexed entry for the selected directories is cleaned and built through
`port -N -s -v destroot`, with its default variants and source dependencies.
The workflow does not test every variant combination or execute upstream test
suites. Dependencies already installed in the CI prefix can be reused.

Index errors, missing Portfiles in the index, build errors, cleanup errors,
wrong OS/CPU, unavailable workers, and incomplete sweeps are not passes.
Known failures and unsupported platforms are reported as failures rather than
silently excluded. An inventory result alone cannot validate a build.

Thousands of native builds can take days or weeks. A timed-out sweep fails.
For initial checks, dispatch with `ports=archivers/zlib`, or a comma-separated
list of directory names. This is reported as partial coverage, not an all-port
pass. The native jobs have a five-day time limit.

## Worker setup

1. Register a modern Linux self-hosted runner on this fork with the custom
   label `ppcports-controller`. It needs Git, Python 3, OpenSSH, and LAN/VPN
   access to both builders. Never expose this runner to untrusted PR jobs.
2. Provision dedicated legacy builders or disposable VM clones. Install a
   native MacPorts/PPCPorts engine, compiler, SDK, and configured fallback ports
   tree in a prefix such as `/opt/ppcports-ci-105` or `/opt/ppcports-ci-106`.
   Its registry must also be inside that prefix. Installations at `/opt/local`
   are refused. Create `PREFIX/etc/macports/ci-builder` to mark the prefix as
   dedicated to CI. The worker must support `portindex -f -e`.
3. Give the CI SSH account noninteractive sudo access to invoke the native
   build script on these dedicated systems. Configure SSH keys and verified
   host keys. Keep the fallback tree and baseline toolchain consistent between
   comparisons; they are pre-provisioned, not bootstrapped by this workflow.
4. Configure repository variables and secrets below, then set
   `PPCPORTS_NATIVE_CI_ENABLED=true`. Until setup is complete, the workflow
   deliberately fails its configuration check and never queues a native job.

| Variable | Value |
| --- | --- |
| `PPCPORTS_105_HOST`, `PPCPORTS_106_HOST` | Builder hostname or IPv4 address |
| `PPCPORTS_105_USER`, `PPCPORTS_106_USER` | SSH account |
| `PPCPORTS_105_PREFIX`, `PPCPORTS_106_PREFIX` | Isolated native installation |
| `PPCPORTS_105_ARCH`, `PPCPORTS_106_ARCH` | `powerpc` (default), or `intel` |
| `PPCPORTS_NATIVE_CI_ENABLED` | `true` after provisioning the controller and builders |

| Secret | Value |
| --- | --- |
| `PPCPORTS_CI_SSH_KEY` | Private deployment key for the dedicated builders |
| `PPCPORTS_CI_KNOWN_HOSTS` | Verified OpenSSH known-hosts entries for both builders |

The worker temporarily prepends this revision's source tree to `sources.conf`
and restores the file on normal completion. It serializes access to each
prefix using `var/macports/ci-build.lock`. A canceled job or disconnected worker
may require an administrator to stop orphaned build processes, restore the
saved source configuration, and remove the lock before retrying. Do not share
these installations with interactive development or applications.

## Results

Each OS uploads a controller log and `native-results.tar.gz`, containing
`system.txt`, `engine.txt`, `portindex.log`, `indexed-ports.tsv`,
`missing-portfiles.txt`, per-port logs, `builds.tsv`, and a summary.
The controller records the tested Git revision separately. Native source and
results remain under `/var/tmp/ppcports-ci/RUN-ATTEMPT-OS-REVISION` for inspection.
The workflow does not publish packages or install the tested top-level ports;
MacPorts installs their build dependencies into the dedicated CI prefix.

These are batch build results against the worker's baseline. Installed
dependency conflicts can cause environment failures. Use a clean builder
snapshot when reproducing one port independently.
