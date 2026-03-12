import type { ReactNode } from 'react';

type PermissionGateProps = {
  children: ReactNode;
  permission: string;
};

export function PermissionGate({ children }: PermissionGateProps) {
  return <>{children}</>;
}
