interface ConnectionHintsProps {
  apiBase: string;
}

export const ConnectionHints = ({ apiBase }: ConnectionHintsProps) => {
  return (
    <div className="hint">
      <div className="hint-content">
        <span className="hint-title">⚡ Connection Tips:</span>
        <span className="hint-text">
          If you see "Failed to fetch" → Ensure FastAPI runs on {apiBase} • Enable CORS • Or use Mock Mode ↑
        </span>
      </div>
    </div>
  );
};
