import { useEffect, useState, useCallback, useRef } from "react";
import { save, reportStorageError } from "./persist";
import { loginEnded, shownPerson } from "../services/account";

export function useServerObject<T extends object>(file: string, fallback: T) {
  const [data, setData] = useState<T>(fallback);
  const failed = useRef(false);

  useEffect(() => {
    failed.current = false;
    fetch(`/api/read.php?file=${file}&person=${shownPerson()}`)
      .then(r => {
        if (r.status === 401 || r.status === 409) loginEnded();
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then(json => setData({ ...fallback, ...(json ?? {}) }))
      .catch(err => {
        failed.current = true;
        setData(fallback);
        reportStorageError(`Laden von ${file} fehlgeschlagen:`, err);
      });
  }, [file]);

  const update = useCallback(
    (updater: T | ((prev: T) => T)) => {
      // Never overwrite data that failed to load.
      if (failed.current) return;

      setData(prev => {
        const value =
          typeof updater === "function" ? updater(prev) : updater;

        save(file, value);

        return value;
      });
    },
    [file]
  );

  return [data, update] as const;
}
