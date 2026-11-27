# Legal checklist (read this before you publish)

**Not legal advice.** This is an engineering checklist that keeps the *design* of
this project away from the usual traps. Verify the current licence text of
anything you add.

---

## 1. Why this design is low-risk

| Risk area | What people usually get wrong | What this project does |
|---|---|---|
| Redistributing Linux | Shipping a distro image inside your installer, then stripping copyright files | **Never redistributes.** The image is fetched from the distributor's server on the user's machine |
| GPL obligations | Linking GPL code into your app and wondering why your app must be GPL | The distro and apps run as **separate processes** inside a VM; your launcher only calls `wsl.exe`. No linking, no derived work |
| Branding / trademark | Renaming Debian to "MyOS", using project logos | Instance stays `Debian`, credit shown, "not affiliated with…" noted |
| Proprietary apps | Auto-downloading Discord/Zoom `.deb` files into a "Linux app store" | Catalog is limited to distro-repository (free) software |
| Install scripts | `curl … | bash` from a blog post | Only `apt-get` from the distro's signed repositories |
| Checksums | Downloading a 90 MB image and never verifying it | SHA-256 pinning; a mismatch deletes the file and refuses to import |

## 2. Publishing checklist

- [ ] `LICENSE` has your real name and year.
- [ ] `NOTICES.md` names the distro, links its source/licence pages, credits it in-app.
- [ ] The distro is **never** in your installer, your repo, or your release binaries.
- [ ] Every download URL is on the distributor's own domain (or Microsoft's).
- [ ] Pinned `sha256` values are filled in `data/sources.json` and refreshed per release.
- [ ] No app in `data/catalog.json` redistributes a non-free binary.
- [ ] The "Legal & Credits" window is reachable from the main screen (it is).
- [ ] README states: "not affiliated with the Debian Project or Microsoft".
- [ ] If you ever add an app that downloads a vendor `.deb`/AppImage directly,
      read section 3 first.

## 3. If you later add vendor downloads (Discord, Zoom, Chrome…)

That is a **different** legal situation from `apt install`, because you become
the distributor of someone else's binary:

1. Vendor licence may forbid redistribution entirely (many do).
2. You would need to reproduce their EULA, not just link it.
3. Their trademarks are used nominatively - no logos, no implication of endorsement.
4. Safer pattern: open the vendor's official download page in the user's browser
   and let *the user* download it. You never host or proxy the file.
5. Even then: never bundle, never pre-cache, never silently install.

## 4. Microsoft / Store specifics

* Using `wsl.exe` as documented is normal application behaviour.
* Do **not** enable Windows optional features, install WSL, or run
  `--import` without a clear, user-confirmed dialog. This project asks first
  (`Set up Debian` button, plus a confirmation dialog naming the size and host).
* If you ship through the Microsoft Store, read the Store Policies - an app that
  silently enables Windows features or downloads large images without consent
  gets rejected. Show size, host, and progress (this app does).
* Consider signing your installer; unsigned downloads trip SmartScreen.

## 5. Privacy

No telemetry, no accounts, no analytics. The only network traffic is the distro
image and distro package downloads, both initiated by the user.

## 6. Trademark wording you can reuse

> Linux® is the registered trademark of Linus Torvalds. Debian is a registered
> trademark of Software in the Public Interest, Inc. Windows, WSL and WSLg are
> trademarks of Microsoft Corporation. This project is an independent front end
> and is not affiliated with, endorsed by, or sponsored by any of them.
