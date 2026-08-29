export default function Loading() {
  return (
    <div className="animate-pulse space-y-6">
      <div className="h-8 bg-surface2 rounded w-1/4"></div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="h-32 bg-surface2 rounded-xl"></div>
        <div className="h-32 bg-surface2 rounded-xl"></div>
        <div className="h-32 bg-surface2 rounded-xl"></div>
      </div>
      <div className="h-64 bg-surface2 rounded-xl"></div>
    </div>
  );
}
