import { useEffect, useId, useRef, type ChangeEvent } from "react";
import button from "../../features/clubs/clubs.module.css";
import { formatFileSize } from "../../lib/format";
import styles from "./FileInput.module.css";

type Props = {
  /** The button text. */
  label: string;
  accept: string;
  multiple?: boolean;
  disabled?: boolean;
  /** The chosen files: the owner keeps them, so it can reject or drop them. */
  files: File[];
  onChange: (files: File[]) => void;
};

function Thumbnail({ file }: { file: File }) {
  const image = useRef<HTMLImageElement>(null);
  useEffect(() => {
    const url = URL.createObjectURL(file);
    if (image.current) image.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return <img ref={image} className={styles.thumbnail} alt="" />;
}

/** A file picker in the design of the app: the native input is hidden but keeps keyboard focus. */
export function FileInput({ label, accept, multiple, disabled, files, onChange }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);

  const choose = (e: ChangeEvent<HTMLInputElement>) => {
    const chosen = Array.from(e.target.files ?? []);
    // `files` is the only state; an emptied input also reports the same file picked again.
    e.target.value = "";
    onChange(chosen);
  };

  const remove = (index: number) => {
    onChange(files.filter((_, i) => i !== index));
    input.current?.focus(); // the pressed button is gone
  };

  return (
    <div className={styles.root}>
      <div className={styles.picker}>
        <input
          ref={input}
          id={id}
          type="file"
          className={styles.input}
          accept={accept}
          multiple={multiple}
          disabled={disabled}
          onChange={choose}
        />
        <label htmlFor={id} className={button.button}>
          {label}
        </label>
        {files.length === 0 && <span className={styles.name}>Файл не обрано</span>}
      </div>
      {files.length > 0 && (
        <ul className={styles.files}>
          {files.map((file, i) => (
            <li key={`${i}-${file.name}`} className={styles.file}>
              <Thumbnail file={file} />
              <span className={styles.name}>
                {file.name} · {formatFileSize(file.size)}
              </span>
              <button
                type="button"
                className={button.button}
                disabled={disabled}
                aria-label={`Прибрати ${file.name}`}
                onClick={() => remove(i)}
              >
                Прибрати
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
