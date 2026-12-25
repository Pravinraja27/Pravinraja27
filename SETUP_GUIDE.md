# PRAVIN RAJA — Animated GitHub Profile Deployment Guide

## 1. Upload Files to `Pravinraja27/Pravinraja27`
Extract this ZIP and push (or upload) all files to the root of your `Pravinraja27/Pravinraja27` repository, preserving the folder structure:

```text
Pravinraja27/
├── README.md
├── SETUP_GUIDE.md
├── assets/
│   ├── header.svg
│   ├── terminal.svg
│   ├── project-customer-ai.svg
│   ├── project-civiclens.svg
│   ├── timeline.svg
│   ├── dashboard.svg
│   ├── activity-panel.svg
│   ├── achievements-panel.svg
│   └── footer.svg
├── scripts/
│   └── generate_dashboard.py
└── .github/
    └── workflows/
        ├── update-dashboard.yml
        └── snake.yml
```

## 2. Enable GitHub Actions Write Permissions (Required Once)
1. Go to **Settings -> Actions -> General** in your `Pravinraja27/Pravinraja27` repo.
2. Scroll to **Workflow permissions**.
3. Select **Read and write permissions** and click **Save**.

## 3. Trigger Both Workflows Manually (First Run)
1. Open the **Actions** tab in your repository.
2. Select **Update Live GitHub Dashboard** -> click **Run workflow** (pulls your live GitHub stats, languages, and recent activity into `assets/dashboard.svg`, `assets/activity-panel.svg`, and `assets/achievements-panel.svg`).
3. Select **Generate Contribution Snake** -> click **Run workflow** (generates the cyber-themed snake on the `output` branch).

After this first run, both workflows update automatically on schedule!
