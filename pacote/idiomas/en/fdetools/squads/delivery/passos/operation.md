Gather from the code and the configuration everything someone needs to operate this system without help.

The document:
1. **Map:** components, integrations, environments and where each one is defined (`file:line`)
2. **Procedures:** install, run, test, deploy, roll back and check health. Give the exact command and the file it comes from. If a procedure does not exist in the repository, say that it does not exist
3. **Configuration:** names of the variables and secrets needed, what they are for and where they are read. Never values
4. **Scheduled jobs and manual processes**
5. **Where it usually breaks:** handled errors, limits and weak points, with what you see when they fail

Cite only commands that the repository supports. Do not fill in with what is common in similar projects.
