import { useEffect, useState } from 'react';
import { Alert, Box, TextField, Typography } from '@mui/material';
import yaml from 'js-yaml';

const SECRET_KEY = /password|secret|token|api[_-]?key|credential/i;

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isScalar(value: unknown): boolean {
  return (
    value === null ||
    value === undefined ||
    typeof value === 'string' ||
    typeof value === 'number' ||
    typeof value === 'boolean'
  );
}

export function parseYamlContent(yamlContent: string | null | undefined): Record<string, unknown> | null {
  if (!yamlContent?.trim()) return null;
  try {
    const parsed = yaml.load(yamlContent);
    if (!isPlainObject(parsed)) return null;
    return parsed;
  } catch {
    return null;
  }
}

interface CaseConfigFormProps {
  testLabel: string;
  value: Record<string, unknown>;
  onChange: (next: Record<string, unknown>) => void;
}

/**
 * Mode 1 case-config editor: top-level scalars as fields; nested maps as JSON textareas.
 * Secret-like keys are omitted from the form.
 */
export default function CaseConfigForm({ testLabel, value, onChange }: CaseConfigFormProps) {
  const entries = Object.entries(value).filter(([key]) => !SECRET_KEY.test(key));
  const scalars = entries.filter(([, v]) => isScalar(v));
  const nested = entries.filter(([, v]) => isPlainObject(v) || Array.isArray(v));

  if (entries.length === 0) {
    return (
      <Alert severity="info" sx={{ mt: 2 }}>
        No editable case-config fields for {testLabel}.
      </Alert>
    );
  }

  const setScalar = (key: string, raw: string, original: unknown) => {
    let nextVal: unknown = raw;
    if (typeof original === 'boolean') {
      nextVal = raw === 'true';
    } else if (typeof original === 'number') {
      const n = Number(raw);
      nextVal = Number.isFinite(n) ? n : raw;
    } else if (original === null && raw === '') {
      nextVal = null;
    }
    onChange({ ...value, [key]: nextVal });
  };

  return (
    <Box mt={2}>
      <Typography variant="subtitle2" gutterBottom>
        Case config — {testLabel}
      </Typography>
      <Typography variant="caption" color="text.secondary" display="block" mb={1.5}>
        Overrides apply to this run only. Sibling YAML on disk is not modified.
      </Typography>
      <Box display="flex" flexDirection="column" gap={1.5}>
        {scalars.map(([key, original]) => (
          <TextField
            key={key}
            size="small"
            fullWidth
            label={key}
            value={original === null || original === undefined ? '' : String(original)}
            onChange={(e) => setScalar(key, e.target.value, original)}
            select={typeof original === 'boolean'}
            SelectProps={typeof original === 'boolean' ? { native: true } : undefined}
            type={typeof original === 'number' ? 'number' : 'text'}
          >
            {typeof original === 'boolean' && (
              <>
                <option value="true">true</option>
                <option value="false">false</option>
              </>
            )}
          </TextField>
        ))}
        {nested.map(([key, original]) => (
          <NestedJsonField
            key={key}
            fieldKey={key}
            value={original}
            onValidChange={(parsed) => onChange({ ...value, [key]: parsed })}
          />
        ))}
      </Box>
    </Box>
  );
}

function NestedJsonField({
  fieldKey,
  value,
  onValidChange,
}: {
  fieldKey: string;
  value: unknown;
  onValidChange: (parsed: unknown) => void;
}) {
  const [text, setText] = useState(() => JSON.stringify(value, null, 2));
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setText(JSON.stringify(value, null, 2));
    setError(null);
  }, [value]);

  return (
    <TextField
      size="small"
      fullWidth
      multiline
      minRows={3}
      label={`${fieldKey} (JSON)`}
      value={text}
      error={Boolean(error)}
      helperText={error || undefined}
      onChange={(e) => {
        const raw = e.target.value;
        setText(raw);
        try {
          const parsed = JSON.parse(raw);
          if (isPlainObject(parsed) || Array.isArray(parsed)) {
            setError(null);
            onValidChange(parsed);
          } else {
            setError('Must be a JSON object or array');
          }
        } catch {
          setError('Invalid JSON');
        }
      }}
      inputProps={{ spellCheck: false, style: { fontFamily: 'monospace', fontSize: 13 } }}
    />
  );
}
