# US-04 secure role access acceptance contract

Issue #6 covers REQ-07, REQ-08 and REQ-19 and depends on US-01 (#3). Initial access uses Django authentication and explicit `Student` and `Instructor` groups. Department Head scope uses `Department.head`.

| Scenario | Expected behavior |
| --- | --- |
| Valid credentials | Create authenticated session and redirect to the authorized role workspace. |
| Invalid credentials | Show a generic error and create no authenticated session. |
| Anonymous protected request | Redirect to sign-in without exposing records. |
| Sign out | End session; subsequent protected requests require sign-in. |
| Student reads own profile | Display the authenticated student's account details. |
| Student changes student ID in URL | Deny access without exposing another student's records. |
| Student posts to an instructor workspace | Deny access. |
| Instructor signs in | Open the instructor workspace and deny access to department administration. |
| Department head opens their workspace | Display only departments assigned to the authenticated head. |

Tests cover role workspaces, login, failed login, POST-only logout, CSRF enforcement, roleless-account denial, cross-student URL isolation and unauthorized workspace POSTs. Department heads land in the Department Head workspace. Multi-role accounts may access each explicitly authorized workspace.

## Dependencies and evidence

Use `python manage.py test academics.test_access` against PostgreSQL. Create synthetic accounts in the `Student` and `Instructor` groups or assign a user as a department head. Sign in at `/accounts/login/`. For a student, open My profile and check that changing the URL to a different student ID returns 404. Sign out and revisit the protected page to verify the login redirect.
