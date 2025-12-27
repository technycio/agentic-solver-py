import { useState } from "react";
import type { ReactNode } from "react";

interface CollapsibleSectionProps {
  title: string;
  children: ReactNode;
  defaultCollapsed?: boolean;
  className?: string;
  count?: number;
  subtitle?: string;
}

export const CollapsibleSection = ({ 
  title, 
  children, 
  defaultCollapsed = false,
  className = "section",
  count,
  subtitle
}: CollapsibleSectionProps) => {
  const [isCollapsed, setIsCollapsed] = useState(defaultCollapsed);

  return (
    <div className={className}>
      <div className="task-header" onClick={() => setIsCollapsed(!isCollapsed)}>
        <h2 className="h2">
          <span className="collapse-icon">{isCollapsed ? '▶' : '▼'}</span>
          {title}
          {subtitle && (
            <small style={{ fontWeight: 400 }}> ({subtitle})</small>
          )}
          {count !== undefined && count > 0 && (
            <span className="task-count">{count}</span>
          )}
        </h2>
      </div>
      
      {!isCollapsed && (
        <div className="section-content">
          {children}
        </div>
      )}
    </div>
  );
};