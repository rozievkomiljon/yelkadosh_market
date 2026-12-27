import React from 'react';

export interface SkeletonProps {
  className?: string;
}

export const Skeleton: React.FC<SkeletonProps> = ({ className = '' }) => (
  <div
    className={`animate-pulse rounded-xl bg-slate-200/80 ${className}`}
    aria-hidden="true"
  />
);

export const ProductCardSkeleton: React.FC = () => (
  <div className="overflow-hidden rounded-card border border-brand-border bg-white p-3">
    <Skeleton className="aspect-square w-full rounded-xl" />
    <div className="mt-3 space-y-2">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-4 w-4/5" />
      <Skeleton className="h-6 w-1/2" />
      <Skeleton className="h-11 w-full rounded-xl" />
    </div>
  </div>
);
