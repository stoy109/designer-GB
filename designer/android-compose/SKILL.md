---
name: designer-android-compose
description: >-
  Use when designing or building Android Jetpack Compose UI, including motion,
  haptics, shared transitions, playful switches, and geometric mascots.
---
# Android Compose

Load this file for Jetpack Compose UI. Read `../style-profile.md` if needed. Spec from `../references/anti-slop.md`. Do not load web CSS recipes. When motion matters, also load [../motion/SKILL.md](../motion/SKILL.md) for the shared frequency gate and reduced-motion rules.

Material 3 is the base. Commit to the locked palette and type; do not ship default purple Material as the brand.

## Reduced motion

```kotlin
fun Context.prefersReducedMotion(): Boolean {
    val scale = Settings.Global.getFloat(
        contentResolver,
        Settings.Global.ANIMATOR_DURATION_SCALE,
        1f,
    )
    return scale == 0f
}
```

If true: snap state changes, keep haptics only when they confirm an action, skip shared-element travel.

## Tactile 3D-lip button + haptic

```kotlin
@Composable
fun CompleteButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val reduce = LocalContext.current.prefersReducedMotion()
    val lip = 4.dp
    val offset by animateDpAsState(
        targetValue = if (pressed) lip else 0.dp,
        animationSpec = if (reduce) snap() else spring(stiffness = Spring.StiffnessMedium),
        label = "lip",
    )
    val view = LocalView.current
    val haptic = LocalHapticFeedback.current

    Box(modifier.height(52.dp)) {
        Box(
            Modifier
                .matchParentSize()
                .offset(y = lip)
                .background(Color(0xFF173D36), RoundedCornerShape(14.dp)),
        )
        Box(
            Modifier
                .matchParentSize()
                .offset(y = offset)
                .background(Color(0xFFFFD447), RoundedCornerShape(14.dp))
                .clickable(
                    enabled = enabled,
                    interactionSource = interaction,
                    indication = null,
                    role = Role.Button,
                ) {
                    haptic.performHapticFeedback(HapticFeedbackType.Confirm)
                    view.playSoundEffect(SoundEffectConstants.CLICK)
                    onClick()
                },
            contentAlignment = Alignment.Center,
        ) {
            Text("Complete", color = Color(0xFF173D36), fontWeight = FontWeight.SemiBold)
        }
    }
}
```

Minimum touch target 48.dp. `:pressed` travel equals the lip height.

## Playful switch

```kotlin
@Composable
fun PlayfulSwitch(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    val reduce = LocalContext.current.prefersReducedMotion()
    val haptic = LocalHapticFeedback.current
    val thumb by animateDpAsState(
        targetValue = if (checked) 22.dp else 2.dp,
        animationSpec = if (reduce) snap() else spring(),
        label = "thumb",
    )
    Row(
        modifier
            .toggleable(
                value = checked,
                role = Role.Switch,
                onValueChange = {
                    haptic.performHapticFeedback(
                        if (it) HapticFeedbackType.ToggleOn else HapticFeedbackType.ToggleOff,
                    )
                    onCheckedChange(it)
                },
            )
            .height(48.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier
                .size(width = 48.dp, height = 28.dp)
                .background(if (checked) Color(0xFF173D36) else Color(0xFFC5D5CF), CircleShape),
        ) {
            Box(
                Modifier
                    .offset(x = thumb, y = 3.dp)
                    .size(22.dp)
                    .background(Color.White, CircleShape),
            )
        }
        Spacer(Modifier.width(8.dp))
        Text("Sound")
    }
}
```

## Shared transitions

```kotlin
@OptIn(ExperimentalSharedTransitionApi::class)
@Composable
fun CatalogNav() {
    var open by remember { mutableStateOf(false) }
    SharedTransitionLayout {
        AnimatedContent(open, label = "catalog") { isOpen ->
            if (!isOpen) {
                Column(
                    Modifier
                        .sharedBounds(
                            rememberSharedContentState("hero"),
                            animatedVisibilityScope = this@AnimatedContent,
                        )
                        .clickable { open = true },
                ) {
                    Image(
                        painterResource(R.drawable.cover),
                        contentDescription = "Season Zero",
                        modifier = Modifier.sharedElement(
                            rememberSharedContentState("cover"),
                            animatedVisibilityScope = this@AnimatedContent,
                        ),
                    )
                    Text("Season Zero")
                }
            } else {
                Column(
                    Modifier.sharedBounds(
                        rememberSharedContentState("hero"),
                        animatedVisibilityScope = this@AnimatedContent,
                    ),
                ) {
                    Image(
                        painterResource(R.drawable.cover),
                        contentDescription = "Season Zero",
                        modifier = Modifier.sharedElement(
                            rememberSharedContentState("cover"),
                            animatedVisibilityScope = this@AnimatedContent,
                        ),
                    )
                    Text("A new game arrives each day.")
                    Button(onClick = { open = false }) { Text("Back") }
                }
            }
        }
    }
}
```

If `prefersReducedMotion()`, skip `SharedTransitionLayout` and swap content immediately.

## Diagonal GenericShape wedge

```kotlin
val Wedge = GenericShape { size, _ ->
    val cut = 16.dp.toPx()
    moveTo(cut, 0f)
    lineTo(size.width, 0f)
    lineTo(size.width - cut, size.height)
    lineTo(0f, size.height)
    close()
}

@Composable
fun WedgeButton(label: String, onClick: () -> Unit) {
    Box(
        Modifier
            .clip(Wedge)
            .background(Color(0xFF16B8F3))
            .clickable(onClick = onClick)
            .padding(horizontal = 20.dp, vertical = 12.dp),
    ) {
        Text(label, color = Color(0xFFF4F8FF))
    }
}
```

Keep the label upright. Do not rotate the `Text`.

## Canvas geometric mascot + tabular numbers

```kotlin
@Composable
fun GeoMascot(mood: String, modifier: Modifier = Modifier) {
    val reduce = LocalContext.current.prefersReducedMotion()
    val eyeScale by animateFloatAsState(
        targetValue = when (mood) {
            "happy" -> 0.35f
            "sleepy" -> 0.15f
            else -> 1f
        },
        animationSpec = if (reduce) snap() else spring(),
        label = "eyes",
    )
    Canvas(modifier.size(80.dp)) {
        val ink = Color(0xFF173D36)
        drawCircle(Color(0xFFFFD447), radius = size.minDimension * 0.38f)
        drawCircle(ink, radius = size.minDimension * 0.38f, style = Stroke(3.dp.toPx()))
        val eyeY = size.height * 0.48f
        val eyeR = 4.dp.toPx() * eyeScale.coerceAtLeast(0.15f)
        drawOval(ink, Offset(size.width * 0.36f - eyeR, eyeY - eyeR), Size(eyeR * 2, eyeR * 2 * eyeScale))
        drawOval(ink, Offset(size.width * 0.64f - eyeR, eyeY - eyeR), Size(eyeR * 2, eyeR * 2 * eyeScale))
    }
}

@Composable
fun Readout(value: String) {
    Text(
        text = value,
        style = LocalTextStyle.current.copy(fontFeatureSettings = "tnum"),
    )
}
```

Celebrate only at milestones. Verify TalkBack labels, 48.dp targets, reduced motion, and dark/light contrast.
