# Contributing to vg_data

Every fact needs a source someone has actually read. A record is only as good
as its citations, so:

1. **Cite a publication**: a university extension publication, USDA, or a
   peer-reviewed trial. Add it to `sources/<id>.yaml` if it isn't there
   (title, publisher, URL, the date you read it, what it's cited for).
2. **Write the fact in our own words.** Facts aren't copyrightable; text is.
   Don't copy sentences or tables wholesale.
3. **Give a range where sources or plants vary** (`[low, high]`), and a
   `note` where sources disagree or say something the fields can't.
4. **Leave a field out rather than guess.** A gap means no source here says.
5. **Say how sure it is**: for light, whether the source names this crop
   (`crop`), its group (`group`), or only gives a rule for most vegetables
   (`general_rule`).
6. Run `python tools/vgdata.py validate` and `python -m pytest tests` before
   a pull request; CI runs them too.

Units are SI (metres, °C); convert from the source's units and note them in
the source's `license_note` if it helps a reviewer.

Remedies, when they come, get a stricter review: someone with horticultural
standing checks them before a release.
