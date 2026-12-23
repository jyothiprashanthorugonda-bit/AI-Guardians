import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
} from "react";
import { useNavigate } from "react-router-dom";
import {
  Eye,
  ExternalLink,
  Image as ImageIcon,
  MapPin,
  RotateCcw,
  ScanSearch,
  Send,
  Upload,
} from "lucide-react";
import { api, ApiClientError } from "../lib/api";
import { formatBytes, getBrowserTimezone, isSafeHttpUrl } from "../lib/urls";
import type { ImageInspectionResponse, UploadResponse } from "../types/api";
import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Input } from "../components/ui/Input";

const ALLOWED_MIME_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const MAX_FILE_BYTES = 4 * 1024 * 1024; // 4 MB (fits serverless 4.5 MB body limit)
const MIN_CAPTION_LEN = 10;
const MAX_CAPTION_LEN = 1000;

export function VerifyPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const [caption, setCaption] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [timezone] = useState<string>(() => getBrowserTimezone());

  const [validationError, setValidationError] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [runningVision, setRunningVision] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);

  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [inspection, setInspection] = useState<ImageInspectionResponse | null>(
    null,
  );

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const applyFile = useCallback(
    (file: File | null) => {
      setValidationError(null);
      setServerError(null);
      setUploadResult(null);
      setInspection(null);

      if (!file) {
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        setSelectedFile(null);
        setPreviewUrl(null);
        return;
      }

      if (!ALLOWED_MIME_TYPES.has(file.type)) {
        setValidationError("Only JPEG, PNG, and WebP images are supported.");
        return;
      }

      if (file.size === 0) {
        setValidationError("The selected file is empty.");
        return;
      }

      if (file.size > MAX_FILE_BYTES) {
        setValidationError("Image exceeds the 4 MB upload limit.");
        return;
      }

      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
    },
    [previewUrl],
  );

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    applyFile(file);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0] ?? null;
    applyFile(file);
  };

  const handleReset = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl(null);
    setCaption("");
    setSourceUrl("");
    setValidationError(null);
    setServerError(null);
    setUploadResult(null);
    setInspection(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleUploadAndInspect = async (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    setServerError(null);

    if (!selectedFile) {
      setValidationError("Select an image to upload first.");
      return;
    }

    const trimmedCaption = caption.trim();
    if (trimmedCaption.length < MIN_CAPTION_LEN) {
      setValidationError(
        `Caption must be at least ${MIN_CAPTION_LEN} characters.`,
      );
      return;
    }
    if (trimmedCaption.length > MAX_CAPTION_LEN) {
      setValidationError(
        `Caption must not exceed ${MAX_CAPTION_LEN} characters.`,
      );
      return;
    }

    const trimmedSource = sourceUrl.trim();
    if (trimmedSource && !isSafeHttpUrl(trimmedSource)) {
      setValidationError("Source URL must start with http:// or https://.");
      return;
    }

    setUploading(true);
    try {
      const uploaded = await api.uploadImage(selectedFile);
      setUploadResult(uploaded);
      const metadata = await api.getImageMetadata(uploaded.image_id);
      setInspection(metadata);
    } catch (err) {
      setServerError(
        err instanceof ApiClientError
          ? err.message
          : "Upload failed. Please try again.",
      );
    } finally {
      setUploading(false);
    }
  };

  const handleRunVision = async () => {
    if (!uploadResult) return;
    setServerError(null);
    setRunningVision(true);
    try {
      const updated = await api.runImageVision(uploadResult.image_id);
      setInspection(updated);
    } catch (err) {
      setServerError(
        err instanceof ApiClientError
          ? err.message
          : "Vision analysis failed. Please try again.",
      );
    } finally {
      setRunningVision(false);
    }
  };

  const handleAnalyze = async () => {
    setValidationError(null);
    setServerError(null);

    if (!selectedFile && !uploadResult) {
      setValidationError("Select an image to analyze first.");
      return;
    }

    const trimmedCaption = caption.trim();
    if (trimmedCaption.length < MIN_CAPTION_LEN) {
      setValidationError(
        `Caption must be at least ${MIN_CAPTION_LEN} characters.`,
      );
      return;
    }
    if (trimmedCaption.length > MAX_CAPTION_LEN) {
      setValidationError(
        `Caption must not exceed ${MAX_CAPTION_LEN} characters.`,
      );
      return;
    }

    const trimmedSource = sourceUrl.trim();
    if (trimmedSource && !isSafeHttpUrl(trimmedSource)) {
      setValidationError("Source URL must start with http:// or https://.");
      return;
    }

    setAnalyzing(true);
    try {
      let imageId = uploadResult?.image_id;
      if (!imageId && selectedFile) {
        const uploaded = await api.uploadImage(selectedFile);
        setUploadResult(uploaded);
        imageId = uploaded.image_id;
      }
      if (!imageId) return;

      const started = await api.analyzeImage({
        image_id: imageId,
        caption: trimmedCaption,
        source_url: trimmedSource || null,
        timezone,
      });
      navigate(`/reports/${encodeURIComponent(started.report_id)}`);
    } catch (err) {
      setServerError(
        err instanceof ApiClientError
          ? err.message
          : "Could not start verification analysis.",
      );
    } finally {
      setAnalyzing(false);
    }
  };

  const captionLength = caption.length;
  const captionCountColor =
    captionLength > MAX_CAPTION_LEN
      ? "text-[#b91c1c] dark:text-[#fca5a5]"
      : "text-[var(--text-muted)]";

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 space-y-6">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
          Verify an image
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Upload an image with its caption to inspect metadata, geolocation, and
          visual observations. Browser timezone:{" "}
          <span className="font-mono text-xs text-[var(--text-secondary)]">
            {timezone}
          </span>
        </p>
      </div>

      <Alert variant="info" title="Third-party AI processing notice">
        Images and captions submitted for analysis are processed by configured
        third-party AI services. Free-tier provider APIs may retain or use
        submitted data under their terms. EXIF GPS coordinates and your identity
        are never sent to search providers.
      </Alert>

      {inspection?.vision.mode === "DEVELOPMENT" && (
        <Alert variant="warning">
          Development mode: no real verification performed. Configure provider
          keys in <code className="font-mono text-xs">backend/.env</code> for
          live vision and reverse-image checks.
        </Alert>
      )}

      {validationError && <Alert variant="error">{validationError}</Alert>}
      {serverError && <Alert variant="error">{serverError}</Alert>}

      <form onSubmit={handleUploadAndInspect} noValidate className="space-y-6">
        <Card className="p-6 space-y-5">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`rounded-2xl border-2 border-dashed p-6 text-center transition-colors ${
              isDragging
                ? "border-[var(--brand)] bg-[var(--brand-tint)]"
                : "border-[var(--border-strong)] obsidian-well"
            }`}
          >
            <input
              ref={fileInputRef}
              id="verify-image-input"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handleFileChange}
              className="sr-only"
            />
            {previewUrl && selectedFile ? (
              <div className="space-y-3">
                <img
                  src={previewUrl}
                  alt="Selected upload preview"
                  className="mx-auto max-h-64 rounded-md border border-[var(--border-subtle)] object-contain"
                />
                <p className="text-xs text-[var(--text-secondary)]">
                  {selectedFile.name} · {formatBytes(selectedFile.size)}
                </p>
                <div className="flex justify-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => fileInputRef.current?.click()}
                  >
                    Replace image
                  </Button>
                </div>
              </div>
            ) : (
              <div className="space-y-3 py-4">
                <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-[var(--brand-tint)] text-[var(--brand)]">
                  <Upload className="h-5 w-5" aria-hidden="true" />
                </span>
                <div className="space-y-1">
                  <p className="text-sm font-medium text-[var(--text-primary)]">
                    Drag and drop an image here, or browse
                  </p>
                  <p className="text-xs text-[var(--text-muted)]">
                    JPEG, PNG, or WebP · Max 4 MB · Max 40 megapixels
                  </p>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => fileInputRef.current?.click()}
                >
                  Browse files
                </Button>
              </div>
            )}
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <label
                htmlFor="verify-caption"
                className="block text-sm font-medium text-[var(--text-primary)]"
              >
                Caption or claim accompanying the image
              </label>
              <span
                className={`text-xs font-mono ${captionCountColor}`}
                aria-live="polite"
              >
                {captionLength} / {MAX_CAPTION_LEN}
              </span>
            </div>
            <textarea
              id="verify-caption"
              name="caption"
              rows={3}
              value={caption}
              onChange={(e) => setCaption(e.target.value)}
              placeholder="Paste the caption as it appeared (10 to 1,000 characters)."
              className="obsidian-well w-full rounded-2xl px-3.5 py-2.5 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] hover:border-[var(--border-strong)]"
              required
            />
          </div>

          <Input
            id="verify-source-url"
            name="source_url"
            type="url"
            label="Source URL (optional)"
            placeholder="https://example.com/post"
            hint="Only http:// or https:// URLs are accepted."
            value={sourceUrl}
            onChange={(e) => setSourceUrl(e.target.value)}
          />

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button type="button" loading={analyzing} onClick={handleAnalyze}>
              <Send className="h-4 w-4" aria-hidden="true" />
              <span>Analyze</span>
            </Button>
            <Button type="submit" variant="secondary" loading={uploading}>
              <ScanSearch className="h-4 w-4" aria-hidden="true" />
              <span>Upload &amp; inspect metadata</span>
            </Button>
            {uploadResult && (
              <Button
                variant="secondary"
                loading={runningVision}
                onClick={handleRunVision}
              >
                <Eye className="h-4 w-4" aria-hidden="true" />
                <span>Run vision &amp; reverse-image check</span>
              </Button>
            )}
            <Button variant="ghost" onClick={handleReset}>
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              <span>Reset</span>
            </Button>
          </div>
        </Card>
      </form>

      {inspection && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-5 space-y-4">
            <div className="flex items-center gap-2">
              <ImageIcon
                className="h-4 w-4 text-[var(--brand)]"
                aria-hidden="true"
              />
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Image &amp; EXIF metadata
              </h2>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-xs text-[var(--text-muted)]">Format</dt>
                <dd className="font-medium text-[var(--text-primary)]">
                  {inspection.format}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--text-muted)]">Dimensions</dt>
                <dd className="font-mono text-xs text-[var(--text-primary)]">
                  {inspection.width} × {inspection.height}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--text-muted)]">
                  Safe display copy size
                </dt>
                <dd className="text-[var(--text-primary)]">
                  {formatBytes(inspection.size_bytes)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--text-muted)]">
                  Metadata status
                </dt>
                <dd className="font-medium text-[var(--text-primary)]">
                  {inspection.metadata.status}
                </dd>
              </div>
            </dl>

            {!inspection.metadata.available ? (
              <p className="obsidian-well rounded-2xl p-3.5 text-sm text-[var(--text-secondary)]">
                No metadata available. This alone says nothing about
                authenticity.
              </p>
            ) : (
              <div className="space-y-3">
                <dl className="divide-y divide-[var(--border-subtle)] rounded-md border border-[var(--border-subtle)] text-sm">
                  {Object.entries(inspection.metadata.fields).map(
                    ([key, value]) => (
                      <div
                        key={key}
                        className="flex justify-between gap-4 px-3 py-2"
                      >
                        <dt className="text-[var(--text-muted)] font-mono text-xs">
                          {key}
                        </dt>
                        <dd className="text-right text-[var(--text-primary)] break-all text-xs">
                          {typeof value === "object" && value !== null
                            ? JSON.stringify(value)
                            : String(value)}
                        </dd>
                      </div>
                    ),
                  )}
                </dl>

                {inspection.metadata.geolocation && (
                  <div className="obsidian-well flex items-start gap-2 rounded-2xl p-3 text-xs text-[var(--text-secondary)]">
                    <MapPin
                      className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--brand)]"
                      aria-hidden="true"
                    />
                    <div>
                      <p className="font-medium text-[var(--text-primary)]">
                        Offline geolocation (local dataset only)
                      </p>
                      <p>{inspection.metadata.geolocation.label}</p>
                    </div>
                  </div>
                )}

                {inspection.metadata.software_hint && (
                  <Alert variant="warning">
                    {inspection.metadata.software_hint}
                  </Alert>
                )}
              </div>
            )}
          </Card>

          <Card className="p-5 space-y-4">
            <div className="flex items-center gap-2">
              <Eye
                className="h-4 w-4 text-[var(--brand)]"
                aria-hidden="true"
              />
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Vision &amp; reverse-image observations
              </h2>
            </div>

            <p className="text-xs text-[var(--text-muted)]">
              {inspection.vision.observation_note}
            </p>

            {inspection.vision.available ? (
              <div className="space-y-3 text-sm">
                {inspection.vision.scene && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                      Scene
                    </h3>
                    <p className="mt-1 text-[var(--text-primary)]">
                      {inspection.vision.scene}
                    </p>
                  </div>
                )}

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                    Objects (model observation)
                  </h3>
                  <p className="mt-1 text-[var(--text-primary)]">
                    {inspection.vision.objects.length > 0
                      ? inspection.vision.objects.join(", ")
                      : "None reported"}
                  </p>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                    Landmarks (model observation)
                  </h3>
                  <p className="mt-1 text-[var(--text-primary)]">
                    {inspection.vision.landmarks.length > 0
                      ? inspection.vision.landmarks.join(", ")
                      : "None recognized"}
                  </p>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                    OCR text
                  </h3>
                  <p className="obsidian-well mt-1 whitespace-pre-wrap rounded-xl p-2.5 font-mono text-xs text-[var(--text-primary)]">
                    {inspection.vision.ocr_text || "No readable text detected."}
                  </p>
                </div>

                {inspection.vision.manipulation_hints.length > 0 && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                      Manipulation hints (not proof)
                    </h3>
                    <ul className="mt-1 list-disc pl-5 text-xs text-[var(--text-secondary)] space-y-1">
                      {inspection.vision.manipulation_hints.map((hint, idx) => (
                        <li key={idx}>{hint}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : (
              <p className="obsidian-well rounded-2xl p-3.5 text-sm text-[var(--text-secondary)]">
                Vision results are unavailable until you run the vision check
                with a configured provider key.
              </p>
            )}

            <div className="space-y-1.5 border-t border-[var(--border-subtle)] pt-3">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                Earlier appearances
              </h3>
              {inspection.vision.earlier_appearances.length > 0 ? (
                <ul className="space-y-1.5 text-xs">
                  {inspection.vision.earlier_appearances.map((item, idx) => (
                    <li key={idx} className="flex items-center gap-1.5">
                      {isSafeHttpUrl(item.url) ? (
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-[var(--brand)] hover:underline break-all"
                        >
                          <span>{item.title}</span>
                          <ExternalLink className="h-3 w-3 shrink-0" />
                        </a>
                      ) : (
                        <span className="text-[var(--text-secondary)]">
                          {item.title}
                        </span>
                      )}
                      {item.date && (
                        <span className="text-[var(--text-muted)]">
                          ({item.date})
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-[var(--text-muted)]">
                  No earlier appearances recorded.
                </p>
              )}
            </div>

            {inspection.limitations.length > 0 && (
              <div className="space-y-1 border-t border-[var(--border-subtle)] pt-3">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                  Limitations
                </h3>
                <ul className="list-disc pl-5 text-xs text-[var(--text-secondary)] space-y-1">
                  {inspection.limitations.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            <p className="border-t border-[var(--border-subtle)] pt-3 text-xs text-[var(--text-muted)]">
              Full claim extraction, web evidence collection, and verdict
              generation will connect to this page in Deliverables 3–4.
            </p>
          </Card>
        </div>
      )}
    </div>
  );
}
