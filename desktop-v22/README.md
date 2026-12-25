# V22 Windows Desktop Client

This is a secure Electron desktop shell for the existing V22 production web application.

- Production URL: https://member-tree-dashboard-demo.onrender.com/
- Backend and database remain hosted by the existing Render service.
- The desktop client does not copy, migrate, or locally store member or financial records.
- Windows installer is built by GitHub Actions using the workflow "Build V22 Windows Desktop Installer".

To build locally:
1. Install Node.js 20 or later.
2. Run `npm install`.
3. Run `npm run dist`.
4. Find the Windows NSIS installer in `dist/`.

The first launch requires an internet connection and the same authorized account access as the web version.
