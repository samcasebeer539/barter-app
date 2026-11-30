import React, { useState, useEffect, useRef } from 'react';
import { View, Text, TouchableOpacity, Dimensions, StyleSheet, Animated, TextInput, Alert } from 'react-native';
import { Image } from 'expo-image';
import { TEXT_LIMITS } from '@/config/textLimits';
import { useKeyboardLiftField } from '@/hooks/useKeyboardLift';
import { startReport } from '@/lib/safety';
import * as ImagePicker from 'expo-image-picker';
import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import TextTicker from 'react-native-text-ticker';
import { globalFonts, colors } from '../styles/globalStyles';
import { Post } from '@/types/index';

// Same cap as the server (MAX_POST_PHOTOS in backend/helpers.py).
const MAX_POST_PHOTOS = 10;

interface PostCardProps {
  post: Post;
  scale?: number;
  cardWidth?: number;
  isSelectMode?: boolean;
  isSelected?: boolean;
  onSelect?: () => void;
  /** The post owner's first name, for reporting (other people's posts). */
  ownerName?: string;
  selectColor?: string;
  isUser?: boolean;
  isEditable?: boolean;
  /** Resolves false if saving failed: the card then stays in edit mode. */
  onSave?: (updated: Post) => Promise<boolean> | void;
  onExitEdit?: () => void;
  onEnterEdit?: () => void;
  /** Remove this post entirely (cancelling a new, incomplete post). */
  onDiscard?: () => void;
  // Query mode: shows circle-question instead of circle-check, single select
  isQueryMode?: boolean;
  isQuerySelected?: boolean;
}

// ── Constants ─────────────────────────────────────────────────────────────────
const HEADER_HEIGHT = 48;
const DESC_LINE_HEIGHT = 20;
const DESC_PAD_TOP = 0;
const DESC_PAD_BOTTOM = 8;
const DOTS_HEIGHT = 24;
const GAP = 8;
const BOTTOM_PADDING = 16;
const DATE_HEIGHT = 20;

const DESC_COLLAPSED_HEIGHT = DESC_PAD_TOP + DESC_LINE_HEIGHT * 2 + DESC_PAD_BOTTOM;
const DESC_EXPANDED_HEIGHT = DESC_PAD_TOP + DESC_LINE_HEIGHT * 10 + DESC_PAD_BOTTOM;

const DATE_BOTTOM = BOTTOM_PADDING;

const ANIMATED_ZONE_COLLAPSED = GAP + DOTS_HEIGHT + GAP + DESC_COLLAPSED_HEIGHT;
const ANIMATED_ZONE_EXPANDED = GAP + DOTS_HEIGHT + GAP + DESC_EXPANDED_HEIGHT;

const BOTTOM_ZONE_COLLAPSED = ANIMATED_ZONE_COLLAPSED + GAP + DATE_HEIGHT + BOTTOM_PADDING;
const BOTTOM_ZONE_EXPANDED = ANIMATED_ZONE_EXPANDED + GAP + DATE_HEIGHT + BOTTOM_PADDING;
// ─────────────────────────────────────────────────────────────────────────────

function formatDate(dateStr?: string): string {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  if (isNaN(d.getTime())) return '';
  return `${d.getMonth() + 1}/${d.getDate()}/${String(d.getFullYear()).slice(-2)}`;
}

const PostCard: React.FC<PostCardProps> = ({
  post,
  scale = 1,
  cardWidth,
  isSelectMode = false,
  isSelected = false,
  onSelect,
  ownerName,
  selectColor = colors.actions.offer,
  isUser = false,
  isEditable = false,
  onSave,
  onExitEdit,
  onDiscard,
  onEnterEdit,
  isQueryMode = false,
  isQuerySelected = false,
}) => {
  const [isDescriptionMode, setIsDescriptionMode] = useState(false);
  const [currentPhotoIndex, setCurrentPhotoIndex] = useState(0);
  const [direction, setDirection] = useState<'forward' | 'backward'>('forward');

  const [draft, setDraft] = useState({
    name: post.name,
    description: post.description,
    photos: post.photos,
  });

  useEffect(() => {
    setDraft({ name: post.name, description: post.description, photos: post.photos });
  }, [post]);

  // Keeps the field you're typing in above the keyboard.
  const kbField = useKeyboardLiftField();

  const updateDraft = (field: keyof typeof draft, value: any) => {
    setDraft(prev => ({ ...prev, [field]: value }));
  };

  // A post needs a title and at least one photo before it can be saved.
  const [saving, setSaving] = useState(false);
  const canSave = draft.name.trim().length > 0 && draft.photos.length > 0 && !saving;
  const handleSave = async () => {
    if (!canSave) return;
    setSaving(true);
    try {
      // Leave edit mode only once it's saved, so a refused post keeps what
      // you typed instead of leaving a blank card.
      if ((await onSave?.({ ...post, ...draft })) === false) return;
    } finally {
      setSaving(false);
    }
    onExitEdit?.();
  };
  // Cancelling a post that was never saved removes it. Posts that existed
  // before editing just revert.
  const handleCancel = () => {
    if (!post._id) {
      onExitEdit?.();
      onDiscard?.();
      return;
    }
    setDraft({ name: post.name, description: post.description, photos: post.photos });
    onExitEdit?.();
  };

  const handleRemovePhoto = (index: number) => {
    const updated = draft.photos.filter((_, i) => i !== index);
    updateDraft('photos', updated);
    if (currentPhotoIndex >= updated.length) setCurrentPhotoIndex(Math.max(0, updated.length - 1));
  };

  // No permission request: the system photo picker doesn't need one (only
  // iOS 10 did). Asking first meant a "Don't Allow" made the button silently
  // do nothing, with no way to ever get the prompt back.
  const handleAddPhoto = async () => {
    let result: ImagePicker.ImagePickerResult;
    try {
      result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsEditing: false,
        quality: 0.85,
      });
    } catch (err) {
      console.error('Photo picker failed:', err);
      Alert.alert("Couldn't open your photos", err instanceof Error ? err.message : String(err));
      return;
    }
    if (!result.canceled && result.assets.length > 0) {
      const updated = [...draft.photos, result.assets[0].uri];
      updateDraft('photos', updated);
      setCurrentPhotoIndex(updated.length - 1);
    }
  };

  const descriptionHeight = useRef(new Animated.Value(DESC_COLLAPSED_HEIGHT)).current;
  const animatedZoneHeight = useRef(new Animated.Value(ANIMATED_ZONE_COLLAPSED)).current;
  const bottomZoneHeight = useRef(new Animated.Value(BOTTOM_ZONE_COLLAPSED)).current;

  useEffect(() => {
    Animated.spring(descriptionHeight, {
      toValue: isDescriptionMode ? DESC_EXPANDED_HEIGHT : DESC_COLLAPSED_HEIGHT,
      useNativeDriver: false,
      damping: 40,
      stiffness: 270,
    }).start();
    Animated.spring(animatedZoneHeight, {
      toValue: isDescriptionMode ? ANIMATED_ZONE_EXPANDED : ANIMATED_ZONE_COLLAPSED,
      useNativeDriver: false,
      damping: 40,
      stiffness: 270,
    }).start();
    Animated.spring(bottomZoneHeight, {
      toValue: isDescriptionMode ? BOTTOM_ZONE_EXPANDED : BOTTOM_ZONE_COLLAPSED,
      useNativeDriver: false,
      damping: 40,
      stiffness: 270,
    }).start();
  }, [isDescriptionMode, descriptionHeight, animatedZoneHeight, bottomZoneHeight]);

  const toggleMode = () => {
    if (!isEditable) setIsDescriptionMode(v => !v);
  };

  const screenWidth = Dimensions.get('window').width;
  const defaultCardWidth = Math.min(screenWidth - 64, 400);
  const finalCardWidth = cardWidth ?? defaultCardWidth;
  const cardHeight = finalCardWidth * (3.5 / 2.5);

  const displayPhotos = (isEditable ? draft.photos : post.photos) ?? [];

  const handlePhotoTap = () => {
    if (displayPhotos.length <= 1) return;
    let idx = currentPhotoIndex;
    let dir = direction;
    if (dir === 'forward') {
      if (idx < displayPhotos.length - 1) {
        idx++;
      } else {
        dir = 'backward';
        idx--;
      }
    } else {
      if (idx > 0) {
        idx--;
      } else {
        dir = 'forward';
        idx++;
      }
    }
    setCurrentPhotoIndex(idx);
    setDirection(dir);
  };

  // Resolve which select icon/state to show
  const showSelectIcon = isSelectMode || isQueryMode || (!isUser && !!onSelect);
  const activeSelectColor = isQueryMode ? colors.actions.query : selectColor;
  const isActiveSelected = isQueryMode ? isQuerySelected : isSelected;
  const selectIconName = isQueryMode
    ? isQuerySelected
      ? 'circle-question'
      : 'circle'
    : isSelected
      ? 'circle-check'
      : 'circle';

  return (
    <View style={[styles.container, { transform: [{ scale }] }]} onStartShouldSetResponder={() => true}>
      <Animated.View style={[styles.container, { transform: [{ scale }] }]}>
        <View style={[styles.card, { width: finalCardWidth, height: cardHeight }]}>
          {/* ── HEADER ─────────────────────────────────────────────────────── */}
          <View style={styles.header}>
            <View style={styles.titleContainer}>
              {isEditable ? (
                <View style={styles.titleEditWrapper}>
                  <TextInput
                    keyboardAppearance="dark"
                    style={[styles.title, styles.titleInput]}
                    value={draft.name}
                    onFocus={kbField.onFocus}
                    onChangeText={v => {
                      updateDraft('name', v);
                      kbField.requestLift();
                    }}
                    placeholder="Item title"
                    maxLength={TEXT_LIMITS.postTitle}
                    returnKeyType="done"
                    placeholderTextColor={colors.ui.cardsecondary}
                  />
                </View>
              ) : (
                <TextTicker
                  key={isSelectMode ? 'select' : 'normal'}
                  style={[styles.title, { marginTop: 12 }]}
                  duration={8000}
                  loop
                  bounce={false}
                  repeatSpacer={20}
                  marqueeDelay={200}
                  ellipsizeMode="tail"
                >
                  {post.name}
                </TextTicker>
              )}

              {!isEditable && <View style={{ flex: 1 }} />}

              {!isEditable && (
                <TouchableOpacity
                  activeOpacity={0.2}
                  onPress={onSelect}
                  accessibilityRole="button"
                  accessibilityLabel={isQueryMode ? 'Ask about this post' : 'Select this post'}
                  accessibilityState={{ selected: isQueryMode ? isQuerySelected : isSelected }}
                  style={[styles.selectIconContainer, { backgroundColor: isActiveSelected ? '#fff' : 'transparent' }]}
                >
                  {showSelectIcon && (
                    <FontAwesome6
                      name={selectIconName}
                      size={24}
                      color={isActiveSelected ? activeSelectColor : '#fff'}
                    />
                  )}
                </TouchableOpacity>
              )}

              {isEditable ? (
                <>
                  <TouchableOpacity
                    testID="post-save"
                    style={styles.iconContainer}
                    onPress={handleSave}
                    disabled={!canSave}
                    accessibilityRole="button"
                    accessibilityLabel="Save post"
                  >
                    <FontAwesome6
                      name="circle-check"
                      size={24}
                      color={canSave ? colors.actions.trade : colors.ui.carddisabled}
                    />
                  </TouchableOpacity>
                  <TouchableOpacity
                    testID="post-cancel"
                    style={styles.iconContainer}
                    onPress={handleCancel}
                    accessibilityRole="button"
                    accessibilityLabel="Cancel editing"
                  >
                    <FontAwesome6 name="circle-xmark" size={24} color={colors.ui.cardsecondary} />
                  </TouchableOpacity>
                </>
              ) : isUser && onEnterEdit && post.traded ? (
                // Traded in a completed trade: stays on your profile, can't
                // be edited, and shows a green check instead of the edit button.
                <View testID="post-traded" style={styles.iconContainer} accessible accessibilityLabel="Traded">
                  <FontAwesome6 name="circle-check" size={24} color={colors.actions.accept} />
                </View>
              ) : isUser && onEnterEdit ? (
                // No edit button in decks that can't edit (e.g. the trade
                // deck). Posts in an active trade show it disabled.
                <TouchableOpacity
                  testID="post-edit"
                  style={styles.iconContainer}
                  onPress={onEnterEdit}
                  disabled={!!post.inTrade}
                  accessibilityRole="button"
                  accessibilityLabel="Edit post"
                >
                  <FontAwesome6
                    name="square-pen"
                    size={24}
                    color={post.inTrade ? colors.ui.carddisabled : colors.ui.cardsecondary}
                  />
                </TouchableOpacity>
              ) : !isUser && post._id ? (
                // Someone else's post: report it.
                <TouchableOpacity
                  testID="post-report"
                  style={styles.iconContainer}
                  onPress={() => startReport({ postId: post._id, name: ownerName })}
                  accessibilityRole="button"
                  accessibilityLabel="Report post"
                >
                  <FontAwesome6 name="circle-exclamation" size={24} color={colors.ui.cardsecondary} />
                </TouchableOpacity>
              ) : null}

              <View style={styles.iconContainer}>
                <FontAwesome6 name="arrows-rotate" size={24} color={colors.ui.cardsecondary} />
              </View>
            </View>
          </View>

          {/* ── VIEW MODE ──────────────────────────────────────────────────── */}
          {!isEditable && (
            <>
              <Animated.View style={[styles.photoWrapper, { bottom: bottomZoneHeight }]}>
                <TouchableOpacity
                  activeOpacity={displayPhotos.length > 1 ? 0.8 : 1}
                  onPress={handlePhotoTap}
                  style={styles.photoTouchable}
                  accessibilityRole="button"
                  accessibilityLabel={displayPhotos.length > 1 ? 'Next photo' : 'Photo'}
                >
                  {displayPhotos.length > 0 ? (
                    <Image
                      source={{ uri: displayPhotos[currentPhotoIndex] }}
                      style={styles.photo}
                      contentFit="cover"
                      cachePolicy="memory-disk"
                      // The photo resizes as the description opens and closes;
                      // re-scaling it to every frame's size made that choppy.
                      allowDownscaling={false}
                    />
                  ) : (
                    <View style={styles.photoPlaceholder} />
                  )}
                </TouchableOpacity>
              </Animated.View>

              <Animated.View style={[styles.bottomZone, { height: bottomZoneHeight }]}>
                <Animated.View style={{ height: animatedZoneHeight, overflow: 'hidden' }}>
                  <View style={styles.dotsRow}>
                    {displayPhotos.length > 1 &&
                      displayPhotos.map((_, index) => (
                        <View
                          key={index}
                          style={[
                            styles.dot,
                            {
                              transform: [{ scale: index === currentPhotoIndex ? 1.4 : 1 }],
                              opacity: index === currentPhotoIndex ? 1 : 0.4,
                            },
                          ]}
                        />
                      ))}
                  </View>

                  <TouchableOpacity activeOpacity={0.9} onPress={toggleMode}>
                    <Animated.View style={[styles.descriptionSection, { height: descriptionHeight }]}>
                      <Text style={styles.descriptionText} numberOfLines={isDescriptionMode ? undefined : 2}>
                        {post.description}
                      </Text>
                    </Animated.View>
                  </TouchableOpacity>
                </Animated.View>
              </Animated.View>

              <Text style={styles.date}>{formatDate(post.date_posted)}</Text>
            </>
          )}

          {/* ── EDIT MODE ──────────────────────────────────────────────────── */}
          {isEditable && (
            <View style={styles.editBody}>
              <View style={styles.editPhotoArea}>
                {displayPhotos.length > 0 ? (
                  <TouchableOpacity
                    activeOpacity={0.9}
                    onPress={handlePhotoTap}
                    style={styles.editPhotoFrame}
                    accessibilityRole="button"
                    accessibilityLabel="Next photo"
                  >
                    <Image
                      source={{ uri: displayPhotos[currentPhotoIndex] }}
                      style={styles.photo}
                      contentFit="cover"
                      cachePolicy="memory-disk"
                    />
                  </TouchableOpacity>
                ) : (
                  <View style={styles.emptyPhotoPlaceholder}>
                    <Text style={styles.emptyPhotoText}>Photos (1 required)</Text>
                  </View>
                )}

                <View style={styles.editPhotoControls}>
                  <TouchableOpacity
                    testID="photo-remove"
                    accessibilityRole="button"
                    accessibilityLabel="Remove photo"
                    style={styles.photoNavButton}
                    onPress={() => handleRemovePhoto(currentPhotoIndex)}
                    disabled={displayPhotos.length === 0}
                  >
                    <FontAwesome6
                      name="circle-minus"
                      size={24}
                      color={displayPhotos.length === 0 ? colors.ui.carddisabled : colors.ui.cardsecondary}
                    />
                  </TouchableOpacity>

                  <View style={styles.editDotsRow}>
                    {displayPhotos.map((_, index) => (
                      <View
                        key={index}
                        style={[
                          styles.dot,
                          {
                            transform: [{ scale: index === currentPhotoIndex ? 1.4 : 1 }],
                            opacity: index === currentPhotoIndex ? 1 : 0.4,
                          },
                        ]}
                      />
                    ))}
                  </View>

                  <TouchableOpacity
                    testID="photo-add"
                    accessibilityRole="button"
                    accessibilityLabel="Add photo"
                    style={styles.photoNavButton}
                    onPress={handleAddPhoto}
                    disabled={displayPhotos.length >= MAX_POST_PHOTOS}
                  >
                    <FontAwesome6
                      name="circle-plus"
                      size={24}
                      color={displayPhotos.length >= MAX_POST_PHOTOS ? colors.ui.carddisabled : colors.ui.cardsecondary}
                    />
                  </TouchableOpacity>
                </View>
              </View>

              <View style={styles.editDescriptionArea}>
                <TextInput
                  keyboardAppearance="dark"
                  style={[styles.descriptionText, styles.descriptionInput]}
                  value={draft.description}
                  onFocus={kbField.onFocus}
                  onChangeText={v => {
                    updateDraft('description', v);
                    kbField.requestLift();
                  }}
                  placeholder="Describe this item (optional)"
                  maxLength={TEXT_LIMITS.postDescription}
                  returnKeyType="done"
                  submitBehavior="blurAndSubmit"
                  placeholderTextColor={colors.ui.cardsecondary}
                  multiline
                  scrollEnabled
                  textAlignVertical="top"
                />
              </View>
            </View>
          )}
        </View>
      </Animated.View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'transparent',
  },
  card: {
    backgroundColor: '#fff',
    borderRadius: 2,
    position: 'relative',
    overflow: 'hidden',
  },
  header: {
    paddingHorizontal: 16,
    height: HEADER_HEIGHT,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  iconContainer: { flexShrink: 0 },
  selectIconContainer: { flexShrink: 0 },
  titleContainer: {
    flex: 1,
    height: '100%',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  title: {
    fontSize: 18,
    lineHeight: 22,
    color: '#000',
    fontFamily: globalFonts.bold,
    flex: 1,
  },
  titleInput: {
    paddingVertical: 0,
    paddingHorizontal: 0,
  },
  titleEditWrapper: {
    flex: 1,
    marginRight: 4,
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 4,
  },
  fieldLabelTitle: {
    lineHeight: 22,
    fontSize: 18,
    color: colors.ui.cardsecondary,
    fontFamily: globalFonts.bold,
  },
  photoWrapper: {
    position: 'absolute',
    top: HEADER_HEIGHT,
    left: 16,
    right: 16,
    borderRadius: 2,
    overflow: 'hidden',
  },
  photoTouchable: {
    flex: 1,
    width: '100%',
    height: '100%',
  },
  photo: {
    width: '100%',
    height: '100%',
  },
  photoPlaceholder: {
    flex: 1,
    backgroundColor: colors.ui.cardsecondary,
    opacity: 0.1,
  },
  bottomZone: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: 16,
    paddingTop: GAP,
    backgroundColor: '#fff',
  },
  dotsRow: {
    height: DOTS_HEIGHT,
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 6,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.ui.cardsecondary,
  },
  descriptionSection: {
    overflow: 'hidden',
    paddingTop: DESC_PAD_TOP,
    paddingBottom: DESC_PAD_BOTTOM,
  },
  descriptionText: {
    fontSize: 16,
    lineHeight: DESC_LINE_HEIGHT,
    color: colors.ui.background,
    fontFamily: globalFonts.regular,
    letterSpacing: 0,
  },
  date: {
    position: 'absolute',
    bottom: DATE_BOTTOM,
    left: 16,
    fontSize: 16,
    lineHeight: DATE_HEIGHT,
    color: colors.ui.cardsecondary,
    fontFamily: globalFonts.regular,
  },
  editBody: {
    flex: 1,
    paddingHorizontal: 16,
    paddingBottom: 16,
    gap: 10,
  },
  editPhotoArea: { gap: 6 },
  editPhotoFrame: {
    width: '100%',
    aspectRatio: 3 / 2,
    borderRadius: 2,
    overflow: 'hidden',
  },
  editPhotoControls: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 6,
  },
  editDotsRow: {
    flex: 1,
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 6,
  },
  photoNavButton: { padding: 0 },
  editDescriptionArea: { flex: 1, gap: 2 },
  descriptionInput: {
    flex: 1,
    paddingVertical: 2,
    textAlignVertical: 'top',
  },
  fieldLabel: {
    fontSize: 16,
    color: colors.ui.cardsecondary,
    fontFamily: globalFonts.regular,
    letterSpacing: -0.1,
    marginBottom: 2,
  },
  emptyPhotoPlaceholder: {
    width: '100%',
    aspectRatio: 4 / 3,
    justifyContent: 'center',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.ui.cardsecondary,
    borderStyle: 'dashed',
    borderRadius: 2,
    gap: 8,
  },
  emptyPhotoText: {
    fontSize: 16,
    color: colors.ui.cardsecondary,
    fontFamily: globalFonts.regular,
  },
});

export default PostCard;
