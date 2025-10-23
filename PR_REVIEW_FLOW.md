# PR Review Flow

## Process
1. Fetch all branches: `git fetch --all`
2. Check open PRs: `gh pr list --state open`
3. Identify PRs by author: `gh pr view <PR#> --json author,title,headRefName`
4. Checkout and test each branch locally
5. Run frontend: `npm install` (if needed) then `npm start` in `client/`
6. Create review branch from `dev`: `git checkout dev && git checkout -b <review_branch_name>`
7. Commit any changes (e.g., package-lock updates from testing)
8. Push and create PR: `gh pr create --title "..." --body "..." --base dev`

## Latest Review (Oct 21, 2025)
- **Parsa (PR #6)**: `feature/disable-buttons` - Disabled WhatsApp/Call buttons on analysis page
- **Arshiya (PR #4)**: `feature/stepper-section` - Updated stepper with animations and styling
- **Review PR**: #7 `parsa_arshia_review` branch for PM review

## Notes
- Always test locally by running the dev server
- Review branch should be based on `dev`
- Keep review commits minimal (just testing artifacts)
- No lengthy documentation - PM reviews the actual PRs
