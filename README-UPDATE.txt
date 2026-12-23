KEYSTROKER update

Changes in this package:
1. Timed typing field blocks copy, cut, paste, drag/drop, context-menu paste, Ctrl/Cmd+C/V/X and Shift+Insert.
2. Admin dashboard now has a clearly visible Existing Passages table with Select / Edit and Delete actions for each Firestore passage.
3. Added responsive styling for the passage management table and controls.

Deployment:
- Replace the files in your GitHub repository with the files from this ZIP.
- Keep your existing Render environment variables unchanged.
- Keep your existing Firestore database unchanged.
- Commit and push; Render should redeploy automatically.

The Select/Edit and Delete buttons require an account whose Firestore users document has role="admin". Delete permanently removes the selected passage document from Firestore after confirmation.
