"use client";

import React, { createContext, useContext, useMemo, useState } from "react";

export type BreadcrumbDynamicData = Record<string, string>;

interface BreadcrumbDataContextValue {
  data: BreadcrumbDynamicData | null;
  setData: (next: BreadcrumbDynamicData | null) => void;
}

const BreadcrumbDataContext = createContext<BreadcrumbDataContextValue | undefined>(
  undefined,
);

export function BreadcrumbDataProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [data, setData] = useState<BreadcrumbDynamicData | null>(null);

  const value = useMemo(() => ({ data, setData }), [data]);

  return (
    <BreadcrumbDataContext.Provider value={value}>
      {children}
    </BreadcrumbDataContext.Provider>
  );
}

export function useBreadcrumbData() {
  const ctx = useContext(BreadcrumbDataContext);
  if (!ctx) {
    throw new Error("useBreadcrumbData must be used within BreadcrumbDataProvider");
  }
  return ctx;
}
