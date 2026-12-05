#!/bin/bash
set -euo pipefail

source_dir=${2:-./docs/_build/dirhtml}
remote="https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"

if [ "$#" -gt 0 ]; then
    version=$1
    [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+-scylla$ ]]
    test -f "$source_dir/$version/index.html"
    # Start from the deployed tree so other versions and shared files survive.
    git clone --depth 1 --single-branch --branch gh-pages "$remote" gh-pages
    rm -rf "gh-pages/$version"
    cp -r "$source_dir/$version" "gh-pages/$version"
    cd gh-pages
    git config --local user.email "action@scylladb.com"
    git config --local user.name "GitHub Action"
    git config --local commit.gpgsign false
    git add -- "$version"
    if git diff --cached --quiet; then exit 0; fi
    git commit -m "Publish docs for $version"
    # A concurrent update must fail instead of replacing its tree.
    git push origin HEAD:refs/heads/gh-pages
    exit 0
fi

# Copy contents
mkdir gh-pages
cp -r "$source_dir/." gh-pages

# Create gh-pages branch
cd gh-pages
git init
git config --local user.email "action@scylladb.com"
git config --local user.name "GitHub Action"
git remote add origin "$remote"
git checkout -b gh-pages

# Deploy
git add .
git commit -m "Publish docs" || true
git push origin gh-pages --force
