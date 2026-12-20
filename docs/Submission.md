# Submission checklist

The intended repository is [abdullah-aamer/CareQ](https://github.com/abdullah-aamer/CareQ). The address is a planned destination until the owner creates it. The course brief header says 20 December 2026. A later paragraph gives an inconsistent 2025 date. Check the instructor’s latest notice for the exact cutoff.

## Publish the code

1. Sign in as **abdullah-aamer**. Create a **public** repository named **CareQ**. Leave GitHub’s initial README, license and gitignore options unchecked.
2. Extract the project ZIP. Open the inner folder containing `README.md`, `run.py` and `requirements.txt`. Upload those contents at the repository root. Avoid uploading only the ZIP or an extra wrapper directory. Include the hidden `.github` and `.gitignore` entries. To preserve dotfiles reliably, use the Git instructions below.
3. Confirm the repository renders the README and image, shows the tests and docs folders, and contains the workflow. Open the link from a signed-out browser to confirm the public source is visible.
4. Under **Settings → Collaborators → Add people**, invite **saimayasmeen4** and the other three team members using their verified usernames. Confirm the invitation status. The brief requires all four invitations. Sharing only the link does not add collaborators.
5. Review the Actions run if enabled. Download a clean copy and start the application using the README. This is a local demo project. Publishing code does not start Flask.
6. Update Section 7.2 of the Word report once the URL and collaborator statuses are known. Record pending invitations honestly. Export an updated PDF if required. Keep registration numbers in the instructor copy only.
7. Submit the SRS and the public repository link through the channel assigned by the instructor. Bring the working local application for the demonstration. Avoid uploading credentials, personal data, database files or a local environment.

### Terminal alternative for an empty remote

Run these commands from the extracted project folder using Git with your own account authentication.

```bash
git init -b main
git add .
git status
git commit -m "Add CareQ clinic booking, queue management, tests and SRS"
git remote add origin https://github.com/abdullah-aamer/CareQ.git
git push -u origin main
```

Use the actual repository name if you choose a different one. Do not force-push over existing work.

[GitHub file upload guide](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository) · [Inviting collaborators](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository)
