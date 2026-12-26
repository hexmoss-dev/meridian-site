# Meridian website

Source for [meridian.hexmoss.org](https://meridian.hexmoss.org/), the website
for the [Meridian](https://github.com/hexmoss-dev/meridian) desktop.

## Structure

Static pages live at the root (`/`, `/gallery/`, `/settings/`, `/architecture/`,
and `404.html`) with shared styling (`style.css`), theme and lightbox behavior
(`theme.js`), and seven-language translations (`i18n.js`).

During deployment, `.github/workflows/deploy.yml` checks out
[hexmoss-dev/meridian](https://github.com/hexmoss-dev/meridian) and builds its
three mdBooks into the published site:

- `docs/guide` -> `/docs/`
- `docs/hig` -> `/hig/`
- `docs/toolkit-book` -> `/toolkit-book/`

## Validation

Check static pages, translations, assets, and links:

```sh
python3 scripts/check-site.py --site-dir .
```

To validate a full assembled site including the three built mdBooks, pass
`--dist-dir dist`.

## License

Website source and scripts are under the MIT license; see [LICENSE](LICENSE).
The bundled Manrope font is under the SIL Open Font License 1.1
([assets/fonts/Manrope-OFL.txt](assets/fonts/Manrope-OFL.txt)). Desktop
screenshots use "Curved teal paper abstract shapes" by Pawel Czerwinski under
the Unsplash License.
