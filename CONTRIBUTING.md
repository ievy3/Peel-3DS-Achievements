# Contributing a set

Sets reach the site, and the devices that fetch from it, only through a pull request that the
maintainer merges. Nobody else can change `main`.

1. Read [docs/authoring.md](docs/authoring.md) and [docs/format.md](docs/format.md).
2. Put a set you have not tried in the game in `drafts/`. Drafts are checked for form but are
   not listed on the site and can not be fetched by a device.
3. A set moves to `sets/` when each of its achievements has been unlocked in the game, and the
   pull request says on which version of the game.
4. Run `python tools/validate.py` before you open the pull request. CI runs it too, and the
   trigger engine on every file.

What is looked at in review: that the addresses have a source, that an achievement can not
unlock by accident (wrong game, title screen, a save that is still loading), that points follow
the scale in the authoring guide, and that the text is plain and your own. A set that copies
the titles or descriptions of another achievement service is not accepted.

Raise `revision` whenever a set in `sets/` changes; devices fetch a set again only when it is
higher than the one they have. Never reuse the `id` of an achievement for a different one.
