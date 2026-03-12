import './styles/product-shell.css';
import { ProductShell } from './features/product/ProductShell';
import { WorkspaceOverview } from './features/product/WorkspaceOverview';

export function App() {
  return (
    <ProductShell>
      <WorkspaceOverview />
    </ProductShell>
  );
}
