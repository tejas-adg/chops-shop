# Chop’s Shop Operating System: image build plan

**Status: preparation, not an image release.** The current Chop’s Shop release provides the working interface and its run/test instructions. The reference Pi also has boot integration that is not part of that release. This plan is for a single ready-to-flash Raspberry Pi 5 image using 64-bit Raspberry Pi OS Lite. There is no image-build command or supported image download yet.

## How the source fits together

```text
Chop's Shop repository
  |-- Shop interface, art, tests, and our future boot/image recipe
  `-- upstream/pi-gen  ->  one exact commit in Raspberry Pi's repo
                              |
                              +-- Debian packages from Debian APT
                              +-- Pi-specific packages from Raspberry Pi APT
                              `-- our future image stage combines all of it
                                  -> chops-shop-pi5-arm64.img.xz
```

`upstream/pi-gen` is a [Git submodule](https://git-scm.com/book/en/v2/Git-Tools-Submodules): Git records a path, URL, and exact commit, not copies of pi-gen's files or commits. This planning branch pins [Raspberry Pi’s pi-gen ARM64/Trixie commit `ac7da689`](https://github.com/RPi-Distro/pi-gen/tree/ac7da68984dee90bee0e581a3dd2af067ec824bd), also referenced by the `2026-12-09-raspios-trixie-arm64` tag. This pins the **builder**, not the versions of the packages served by APT. The pin has not been qualified as a full Chop’s Shop image baseline yet.

Once the preparation branch is published or merged, the checkout commands below will fetch that linked builder. Check out the branch containing the submodule; v1.0.7 predates it.

```sh
# New checkout of a ref that includes the submodule:
git clone --recurse-submodules https://github.com/tejas-adg/chops-shop.git
# Or, from an existing checkout after switching to that ref:
git submodule update --init upstream/pi-gen
```

A plain clone still gets everything needed to develop the Shop itself. It will not pull dependencies or run a privileged build on someone’s computer.

### Which parts get downloaded, and when?

| Upstream | Role | How it is obtained |
| --- | --- | --- |
| [Raspberry Pi pi-gen](https://github.com/RPi-Distro/pi-gen) | Builds the card image; its Lite stages assemble the base system. | Pinned Git submodule, fetched on request. |
| [Debian packages and security updates](https://www.debian.org/distrib/packages) | Supply the base Linux userspace and most runtime dependencies. | APT downloads the selected packages **during the image build**, from the signed repositories configured by pi-gen. |
| [Raspberry Pi packages](https://archive.raspberrypi.com/debian/) and [Raspberry Pi’s Linux tree](https://github.com/raspberrypi/linux) | Provide Pi-specific integration, including the packaged kernel. | Use Pi's packaged kernel and needed firmware; no kernel clone or rebuild for the first image. |
| [Mainline Linux](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/) and [Debian Sources](https://sources.debian.org/) | Trace the upstream kernel and Debian source packages. | References, not submodules; resolve the actual corresponding source from each exact packaged version before binary distribution. |

## What we would add next

1. **One Chop’s Shop pi-gen stage after Lite.** Add the Shop and runtime dependencies, boot palette and redistributable intro assets, kiosk startup and an optional version-checked violet Cage build. Preserve normal kernel/firmware and security update paths. The reference setup remains the test case, never the base disk image.
2. **A clean first boot and recovery path.** Use fresh credentials/setup as appropriate, no default remote access, no private data or host keys in the image. Test able-to-recover boot, normal shutdown, and a security update on a spare Pi 5 card.
3. **An auditable release.** Record the build inputs and package versions, preserve notices, confirm exact firmware and art rights, and make matching source available where required. A builder pin or an upstream homepage doesn’t substitute for those sources. Export one `.img.xz` with a checksum for [Imager → Use Custom](https://www.raspberrypi.com/documentation/computers/imager.html), not as a tracked Git file.

Before building: lock the release inputs, choose licensing for the project-owned files, resolve the current Shop boot assets and service definitions into a portable stage, and verify the assembled image. The pointer in this branch is a starting point, not a claim that those gates have passed.
