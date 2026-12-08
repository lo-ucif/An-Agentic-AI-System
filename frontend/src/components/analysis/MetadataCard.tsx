import React from 'react';
import {
  Compass,
  FileCode2,
  FileType,
  HardDrive,
  Maximize,
  Palette,
} from 'lucide-react';
import { formatFileSize } from '../upload/ImageUploader';
import type {
  BackendImageMetadata,
  ImageOrientation,
  LocalImageFileInfo,
} from '../../types/analysis';

interface MetadataCardProps {
  localImage: LocalImageFileInfo | null;
  backendMetadata: BackendImageMetadata | null | undefined;
}

function formatColorMode(channels: number | undefined): string {
  if (channels === 1) return 'Grayscale (1 channel)';
  if (channels === 3) return 'RGB (3 channels)';
  if (channels === 4) return 'RGBA (4 channels)';
  if (typeof channels === 'number') return `${channels} channels`;
  return 'Not available (pending backend)';
}

function getOrientation(width: number, height: number): ImageOrientation {
  if (width > height) return 'Landscape';
  if (height > width) return 'Portrait';
  return 'Square';
}

export const MetadataCard: React.FC<MetadataCardProps> = ({
  localImage,
  backendMetadata,
}) => {
  const width = backendMetadata?.width ?? localImage?.width ?? null;
  const height = backendMetadata?.height ?? localImage?.height ?? null;
  const fileSize =
    backendMetadata && backendMetadata.file_size > 0
      ? backendMetadata.file_size
      : (localImage?.fileSize ?? null);
  const format = backendMetadata?.format ?? localImage?.format ?? null;
  const fileType =
    localImage?.fileType ??
    (format ? `image/${format.toLowerCase()}` : null);
  const orientation =
    width !== null && height !== null ? getOrientation(width, height) : null;
  const colorMode = backendMetadata
    ? formatColorMode(backendMetadata.channels)
    : localImage
      ? 'Pending check'
      : null;

  const rows = [
    {
      label: 'File Type',
      value: fileType ?? '—',
      icon: FileType,
    },
    {
      label: 'Dimensions',
      value: width !== null && height !== null ? `${width} × ${height} px` : '—',
      icon: Maximize,
    },
    {
      label: 'File Size',
      value: fileSize !== null ? formatFileSize(fileSize) : '—',
      icon: HardDrive,
    },
    {
      label: 'Color Mode',
      value: colorMode ?? '—',
      icon: Palette,
    },
    {
      label: 'Image Format',
      value: format ?? '—',
      icon: FileCode2,
    },
    {
      label: 'Orientation',
      value: orientation ?? '—',
      icon: Compass,
    },
  ];

  return (
    <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6">
      <div className="mb-3">
        <h2 className="text-base font-semibold text-slate-900">
          Image Metadata
        </h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Extracted screenshot properties
        </p>
      </div>

      <dl className="divide-y divide-slate-100">
        {rows.map(({ label, value, icon: Icon }) => (
          <div
            key={label}
            className="py-2.5 flex items-center justify-between gap-3 text-sm"
          >
            <dt className="flex items-center gap-2 text-slate-500">
              <Icon className="h-4 w-4 text-teal-700/80 shrink-0" />
              <span>{label}</span>
            </dt>
            <dd className="font-medium text-slate-900 text-right truncate">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
};
