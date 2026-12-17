![Metrics](https://github.com/gallis-local/gallis-local/blob/main/github-metrics.svg)

## GitHub metrics

`.github/workflows/metrics.yml` renders `github-metrics.svg` with [lowlighter/metrics](https://github.com/lowlighter/metrics), then [`actions/style-metrics`](actions/style-metrics) embeds Inter (so the text looks the same on every machine), re-measures the height in headless Chrome so nothing is clipped, adds a `viewBox` so the image scales to any width, and writes a light copy (`github-metrics.svg`) and a dark copy (`github-metrics-dark.svg`) in GitHub's Primer colours.

Any repository can use it after its own lowlighter step:

```yaml
- uses: lowlighter/metrics@latest
  with:
    # ...your options
    output_action: none
- uses: gallis-local/.github/actions/style-metrics@main
```

Show it so it follows the reader's theme:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="github-metrics-dark.svg">
  <img src="github-metrics.svg" alt="GitHub metrics" width="480">
</picture>
```
