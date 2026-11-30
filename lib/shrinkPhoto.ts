// lib/shrinkPhoto.ts
//
// Photos straight from the camera roll are often 3-5 MB. Before uploading,
// scale them so the longer side is at most MAX_SIDE pixels and save as a
// compressed JPEG (usually a few hundred KB), so every feed tile and card
// downloads far less. Small photos keep their size and are only recompressed.
//
// Re-saving also drops the photo's hidden data (EXIF), including the GPS
// spot it was taken at, often someone's home. So the original is never
// uploaded: if the copy can't be made, the upload stops with a message.
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';

const MAX_SIDE = 1080;
const QUALITY = 0.8;

export const PHOTO_PROCESS_ERROR =
  "That photo couldn't be prepared for upload. Try a different photo, or take a screenshot of it and use that.";

/** A local URI of a smaller JPEG copy of the photo, without its hidden
 *  location data. Throws (with PHOTO_PROCESS_ERROR) if it can't be made. */
export async function shrinkPhoto(uri: string, maxSide = MAX_SIDE): Promise<string> {
  const context = ImageManipulator.manipulate(uri);
  try {
    let image = await context.renderAsync();
    const { width, height } = image;
    if (Math.max(width, height) > maxSide) {
      context.resize(width >= height ? { width: maxSide } : { height: maxSide });
      image.release();
      image = await context.renderAsync();
    }
    const saved = await image.saveAsync({ compress: QUALITY, format: SaveFormat.JPEG });
    image.release();
    return saved.uri;
  } catch (err) {
    console.warn('Could not prepare photo:', err);
    throw new Error(PHOTO_PROCESS_ERROR);
  } finally {
    context.release();
  }
}
