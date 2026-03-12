import { AppShell } from '../../platform/AppShell';
import { AuthProvider } from '../../platform/providers/AuthProvider';
import { I18nProvider } from '../../platform/providers/I18nProvider';
import { ThemeProvider } from '../../platform/providers/ThemeProvider';
import { PermissionGate } from '../../platform/security/PermissionGate';

export default function EnterpriseDashboard() {
  return (
    <ThemeProvider>
      <I18nProvider>
        <AuthProvider>
          <AppShell
            title="Enterprise Workspace"
            sidebar={
              <nav>
                <a href="#overview">Overview</a>
                <a href="#projects">Projects</a>
                <a href="#tasks">Tasks</a>
                <a href="#admin">Admin</a>
              </nav>
            }
          >
            <PermissionGate permission="dashboard:view">
              <section id="overview">
                <h2>Program Overview</h2>
                <p>Contract-driven frontend shell for enterprise collaboration workflows.</p>
              </section>
            </PermissionGate>
          </AppShell>
        </AuthProvider>
      </I18nProvider>
    </ThemeProvider>
  );
}
