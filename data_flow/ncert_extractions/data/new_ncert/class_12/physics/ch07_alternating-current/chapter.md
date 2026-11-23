# ALTERNATING CURRENT

*Physics · Class 12 · new NCERT · chapter 7 · reprint 2026-27*

*Printed pages 178–200*

## Chapter Seven

## 7.1 Introduction

We have so far considered direct current (dc) sources and circuits with dc sources. These currents do not change direction with time. But voltages and currents that vary with time are very common. The electric mains supply in our homes and offices is a voltage that varies like a sine function with time. Such a voltage is called *alternating voltage* (ac voltage) and the current driven by it in a circuit is called the *alternating current* (ac current)*****. Today, most of the electrical devices we use require ac voltage. This is mainly because most of the electrical energy sold by power companies is transmitted and distributed as alternating current. The main reason for preferring use of ac voltage over dc voltage is that ac voltages can be easily and efficiently converted from one voltage to the other by means of transformers. Further, electrical energy can also be transmitted economically over long distances. AC circuits exhibit characteristics which are exploited in many devices of daily use. For example, whenever we tune our radio to a favourite station, we are taking advantage of a special property of ac circuits – one of many that you will study in this chapter.

**\*** The phrases *ac voltage* and *ac current* are contradictory and redundant, respectively, since they mean, literally, *alternating current voltage* and *alternating current current*. Still, the abbreviation *ac* to designate an electrical quantity displaying simple harmonic time dependance has become so universally accepted that we follow others in its use. Further, *voltage* – another phrase commonly used means potential difference between two points.

## 7.2 AC Voltage Applied to a Resistor

![](https://d30lmobgrc5gb8.cloudfront.net/general/20112026/ncert/2026-27/PHY12L/ch07/p178_fig01-d214787e_20112026.png)

Figure 7.1 shows a resistor connected to a source ε of ac voltage. The symbol for an ac source in a circuit diagram is . We consider a source which produces sinusoidally varying potential difference across its terminals. Let this potential difference, also called ac voltage, be given by

$$
v = v_m \sin \omega t \tag{7.1}
$$

where vₘ is the amplitude of the oscillating potential difference and ω is its angular frequency.

![FIGURE 7.1 AC voltage applied to a resistor.](https://d30lmobgrc5gb8.cloudfront.net/general/20112026/ncert/2026-27/PHY12L/ch07/p178_fig02-9216aedb_20112026.png)

**FIGURE 7.1** AC voltage applied to a resistor.

NICOLA TESLA (1856 – 1943)

**Nicola Tesla (1856 – 1943)** Serbian-American scientist, inventor and genius. He conceived the idea of the rotating magnetic field, which is the basis of practically all alternating current machinery, and which helped usher in the age of electric power. He also invented among other things the induction motor, the polyphase system of ac power, and the high frequency induction coil (the Tesla coil) used in radio and television sets and other electronic equipment. The SI unit of magnetic field is named in his honour.

To find the value of current through the resistor, we apply Kirchhoff’s loop rule ∑*ε*(t) = 0 (refer to Section 3.12), to the circuit shown in Fig. 7.1 to get

$$
v_m \sin \omega t = i R
$$

$$
i = \frac{v_m}{R} \sin \omega t
$$

Since *R* is a constant, we can write this equation as

$$
i = i_m \sin \omega t \tag{7.2}
$$

where the current amplitude iₘ is given by

![FIGURE 7.2 In a pure resistor, the voltage and current are in phase. The minima, zero and maxima occur at the same respective times.](https://d30lmobgrc5gb8.cloudfront.net/general/20112026/ncert/2026-27/PHY12L/ch07/p178_fig03_20112026.png)

**FIGURE 7.2** In a pure resistor, the voltage and current are in phase. The minima, zero and maxima occur at the same respective times.

$$
i_m = \frac{v_m}{R} \tag{7.3}
$$

Equation (7.3) is Ohm’s law, which for resistors, works equally well for both ac and dc voltages. The voltage across a pure resistor and the current through it, given by Eqs. (7.1) and (7.2) are plotted as a function of time in Fig. 7.2. Note, in particular that both *v* and *i* reach zero, minimum and maximum values at the same time. Clearly, *the voltage* and *current are in phase with each other*.

We see that, like the applied voltage, the current varies sinusoidally and has corresponding positive and negative values during each cycle. Thus, the sum of the instantaneous current values over one complete cycle is zero, and the average current is zero. The fact that the average current is zero, however, does not mean that the average power consumed is zero and that there is no dissipation of electrical energy. As you know, Joule heating is given by *i*²*R* and depends on *i*² (which is always positive whether *i* is positive or negative) and not on *i*. Thus, there is Joule heating and dissipation of electrical energy when an ac current passes through a resistor.

![](https://d30lmobgrc5gb8.cloudfront.net/general/20112026/ncert/2026-27/PHY12L/ch07/p179_fig01-8d4d3263_20112026.png)

The instantaneous power dissipated in the resistor is

$$
p = i^2 R = i_m^2 R \sin^2 \omega t \tag{7.4}
$$

The average value of *p* over a cycle is*****

$$
\overline{p} = < i^2 R > = < i_m^2 R \sin^2 \omega t > \tag{7.5}
$$

where the bar over a letter (here, *p*) denotes its average value and <......> denotes taking average of the quantity inside the bracket. Since, *i*²ₘ and R are constants,

**George Westinghouse (1846 – 1914)** A leading proponent of the use of alternating current over direct current. Thus, he came into conflict with Thomas Alva Edison, an advocate of direct current. Westinghouse was convinced that the technology of alternating current was the key to the electrical future. He founded the famous Company named after him and enlisted the services of Nicola Tesla and other inventors in the development of alternating current motors and apparatus for the transmission of high tension current, pioneering in large scale lighting.

GEORGE WESTINGHOUSE (1846 – 1914)

$$
\overline{p} = i_m^2 R < \sin^2 \omega t > \tag{7.5}
$$

Using the trigonometric identity, sin² ω*t* = 1/2 (1– cos 2ω*t*), we have < sin² ωt > = (1/2) (1– < cos 2ω*t >*) and since < cos2ω*t >* = 0******, we have,

$$
< \sin^2 \omega t > = \frac{1}{2}
$$

Thus,

$$
\overline{p} = \frac{1}{2} i_m^2 R \tag{7.5}
$$

To express ac power in the same form as dc power (*P* = *I*²*R*), a special value of current is defined and used. It is called, *root mean square* (rms) or *effective current* (Fig. 7.3) and is denoted by Iᵣₘₛ or *I*.

![FIGURE 7.3 The rms current I is related to the peak current iₘ by I = iₘ / √2 = 0.707 iₘ.](https://d30lmobgrc5gb8.cloudfront.net/general/20112026/ncert/2026-27/PHY12L/ch07/p179_fig02_20112026.png)

**FIGURE 7.3** The rms current *I* is related to the peak current iₘ by *I =* iₘ / √2 = 0.707 iₘ.

**\*** The average value of a function *F* (*t*) over a period *T* is given by $\displaystyle \langle F(t) \rangle = \frac{1}{T} \int\limits_{0}^{T} F(t)\,\mathrm{d}t$

$$
\textcolor{#00AEEF}{\textbf{**}}\;\; < \cos 2\omega t > = \frac{1}{T} \int_{0}^{T} \cos 2\omega t \, dt = \frac{1}{T} \left[ \frac{\sin 2\omega t}{2\omega} \right]_{0}^{T} = \frac{1}{2\omega T} \left[ \sin 2\omega T - 0 \right] = 0
$$

It is defined by

$$
I = \sqrt{\overline{i^2}} = \sqrt{\frac{1}{2} i_m^2} = \frac{i_m}{\sqrt{2}} \\ = 0.707 \, i_m \tag{7.6}
$$

In terms of *I*, the average power, denoted by *P* is

$$
P = \overline{p} = \frac{1}{2} i_m^2 R = I^2 R \tag{7.7}
$$

Similarly, we define the *rms voltage* or *effective voltage* by

$$
V = \frac{v_m}{\sqrt{2}} = 0.707 \, v_m \tag{7.8}
$$

From Eq. (7.3), we have

$$
v_m = i_m R \\ \text{or,} \quad \frac{v_m}{\sqrt{2}} = \frac{i_m}{\sqrt{2}} R \\ \text{or,} \quad V = IR \tag{7.9}
$$

Equation (7.9) gives the relation between ac current and ac voltage and is similar to that in the dc case. This shows the advantage of introducing the concept of rms values. In terms of rms values, the equation for power [Eq. (7.7)] and relation between current and voltage in ac circuits are essentially the same as those for the dc case.

It is customary to measure and specify rms values for ac quantities. For example, the household line voltage of 220 V is an rms value with a peak voltage of

$$
v_m = \sqrt{2} \ V = (1.414)(220 \text{ V}) = 311 \text{ V}
$$

In fact, the *I* or rms current is the equivalent dc current that would produce the same average power loss as the alternating current. Equation (7.7) can also be written as

$$
P = V^2 / R = I V \quad (\text{since } V = I R)
$$

**Example 7.1** A light bulb is rated at 100W for a 220 V supply. Find (a) the resistance of the bulb; (b) the peak voltage of the source; and (c) the rms current through the bulb. **Solution** (a) We are given *P* = 100 W and *V* = 220 V. The resistance of the bulb is

$$
R = \frac{V^{2}}{P} = \frac{\left(220\,\mathrm{V}\right)^{2}}{100\,\mathrm{W}} = 484\Omega
$$

- (b) The peak voltage of the source is

 **Example 7.1**

$$
v_{m} = \sqrt{2}V = 311\,\mathrm{V}
$$

- (c) Since, *P* = *I V*

$$
I = \frac{P}{V} = \frac{100\,\mathrm{W}}{220\,\mathrm{V}} = 0.454\,\mathrm{A}
$$

## 7.3 Representation of AC Current and Voltage by Rotating Vectors — Phasors

In the previous section, we learnt that the current through a resistor is in phase with the ac voltage. But this is not so in the case of an inductor, a capacitor or a combination of these circuit elements. In order to show phase relationship between voltage and current in an ac circuit, we use the notion of *phasors*. The analysis of an ac circuit is facilitated by the use of a phasor diagram. A phasor***** is a vector which rotates about the origin with angular speed ω, as shown in Fig. 7.4. The vertical components of phasors **V** and **I** represent the sinusoidally varying quantities *v* and *i*. The magnitudes of phasors **V** and **I** represent the amplitudes or the peak values vₘ and iₘ of these oscillating quantities. Figure 7.4(a) shows the voltage and current phasors and their relationship at time t₁ for the case of an ac source connected to a resistor *i*.e., corresponding to the circuit shown in Fig. 7.1. The projection of voltage and current phasors on vertical axis, i.e., vₘ sinω *t* and iₘ sinω *t*, respectively represent the value of voltage and current at that instant. As they rotate with frequency ω, curves in Fig. 7.4(b) are generated.

![FIGURE 7.4 (a) A phasor diagram for the circuit in Fig 7.1. (b) Graph of v and i versus ωt.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p181_fig01_13112026.png)

**FIGURE 7.4** (a) A phasor diagram for the circuit in Fig 7.1. (b) Graph of *v* and *i* versus ω*t*.

From Fig. 7.4(a) we see that phasors **V** and **I** for the case of a resistor are in the same direction. This is so for all times. This means that the phase angle between the voltage and the current is zero.

## 7.4 AC Voltage Applied to an Inductor

Figure 7.5 shows an ac source connected to an inductor. Usually, inductors have appreciable resistance in their windings, but we shall assume that this inductor has negligible resistance. Thus, the circuit is a purely inductive ac circuit. Let the voltage across the source be *v* = vₘ sinω *t*. Using the Kirchhoff’s loop rule, ∑*ε*(t) = 0, and since there is no resistor in the circuit,

![FIGURE 7.5 An ac source connected to an inductor.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p181_fig02_13112026.png)

**FIGURE 7.5** An ac source connected to an inductor.

$$
v - L \frac{\mathrm{d}i}{\mathrm{d}t} = 0 \tag{7.10}
$$

where the second term is the self-induced Faraday emf in the inductor; and *L* is the self-inductance of

**\*** Though voltage and current in ac circuit are represented by phasors – rotating vectors, they are not vectors themselves. They are scalar quantities. It so happens that the amplitudes and phases of harmonically varying scalars combine mathematically in the same way as do the projections of rotating vectors of corresponding magnitudes and directions. The *rotating vectors* that *represent* harmonically varying scalar quantities are introduced only to provide us with a simple way of adding these quantities using a rule that we already know. the inductor. The negative sign follows from Lenz’s law (Chapter 6). Combining Eqs. (7.1) and (7.10), we have

$$
\frac{\mathrm{d}i}{\mathrm{d}t} = \frac{v}{L} = \frac{v_m}{L} \sin \omega t \tag{7.11}
$$

Equation (7.11) implies that the equation for *i*(*t*), the current as a function of time, must be such that its slope d*i*/d*t* is a sinusoidally varying quantity, with the same phase as the source voltage and an amplitude given by vₘ/L. To obtain the current, we integrate d*i*/d*t* with respect to time:

Interactive animation on Phasor diagrams of ac circuits containing, R, L, C and RLC series circuits:

$$
\int \frac{\mathrm{d}i}{\mathrm{d}t} \mathrm{d}t = \frac{v_m}{L} \int \sin(\omega t) \mathrm{d}t
$$

and get,

$$
i = -\frac{v_m}{\omega L} \cos(\omega t) + \text{constant}
$$

The integration constant has the dimension of current and is time-independent. Since the source has an emf which oscillates symmetrically about zero, the current it sustains also oscillates symmetrically about zero, so that no constant or time-independent component of the current exists. Therefore, the integration constant is zero.

http://www.animations.physics.unsw.edu.au//jw/AC.html

Using

$$
-\cos(\omega t) = \sin\left(\omega t - \frac{\pi}{2}\right)
$$

$$
i = i_m \sin\left(\omega t - \frac{\pi}{2}\right) \tag{7.12}
$$

$$
i_m = \frac{v_m}{\omega L}
$$

is the amplitude of the current. The quantity ω *L* is analogous to the resistance and is called *inductive reactance*, denoted by XL:

where

$$
X_L = \omega L \tag{7.13}
$$

The amplitude of the current is, then

$$
i_m = \frac{v_m}{X_L} \tag{7.14}
$$

The dimension of inductive reactance is the same as that of resistance and its SI unit is ohm (Ω). The inductive reactance limits the current in a purely inductive circuit in the same way as the resistance limits the current in a purely resistive circuit. The inductive reactance is directly proportional to the inductance and to the frequency of the current.

A comparison of Eqs. (7.1) and (7.12) for the source voltage and the current in an inductor shows that the current lags the voltage by π/2 or one-quarter (1/4) cycle. Figure 7.6 (a) shows the voltage and the current phasors in the present case at instant *t*₁. The current phasor **I** is π/2 behind the voltage phasor **V**. When rotated with frequency ω counter-clockwise, they generate the voltage and current given by Eqs. (7.1) and (7.12), respectively and as shown in Fig. 7.6(b).

![FIGURE 7.6 (a) A Phasor diagram for the circuit in Fig. 7.5.
(b) Graph of v and i versus ωt.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p183_fig01_13112026.png)

**FIGURE 7.6** (a) A Phasor diagram for the circuit in Fig. 7.5.
(b) Graph of *v* and *i* versus ω*t*.

We see that the current reaches its maximum value later than the voltage by one-fourth of a period [T/4 = (π/2)/*ω*]. You have seen that an inductor has reactance that limits current similar to resistance in a dc circuit. Does it also consume power like a resistance? Let us try to find out.

The instantaneous power supplied to the inductor is

$$
\begin{aligned} p_L = i v &= i_m \sin\left(\omega t - \frac{\pi}{2}\right) \times v_m \sin(\omega t) \\ &= -i_m v_m \cos(\omega t) \sin(\omega t) \\ &= -\frac{i_m v_m}{2} \sin(2\omega t) \end{aligned}
$$

So, the average power over a complete cycle is

$$
P_{\mathrm{L}} = \left\langle -\frac{i_m v_m}{2} \sin(2\omega t) \right\rangle = -\frac{i_m v_m}{2} \left\langle \sin(2\omega t) \right\rangle = 0,
$$

since the average of sin (2ω*t*) over a complete cycle is zero.

Thus, the *average power supplied to an inductor over one complete cycle is zero*.

**Example 7.2** A pure inductor of 25.0 mH is connected to a source of 220 V. Find the inductive reactance and rms current in the circuit if the frequency of the source is 50 Hz. **Solution** The inductive reactance,

$$
X_L = 2 \pi \nu L = 2 \times 3.14 \times 50 \times 25 \times 10^{-3} \, \Omega \\ = 7.85 \Omega
$$

 **Example 7.2**

The rms current in the circuit is

$$
I = \frac{V}{X_L} = \frac{220\,\mathrm{V}}{7.85\,\Omega} = 28\mathrm{A}
$$

## 7.5 AC Voltage Applied to a Capacitor

Figure 7.7 shows an ac source ε generating ac voltage *v* = vₘ sin ωt connected to a capacitor only, a purely capacitive ac circuit.

When a capacitor is connected to a voltage source in a dc circuit, current will flow for the short time required to charge the capacitor. As charge accumulates on the capacitor plates, the voltage across them increases, opposing the current. That is, a capacitor in a dc circuit will limit or oppose the current as it charges. When the capacitor is fully charged, the current in the circuit falls to zero.

![FIGURE 7.7 An ac source connected to a capacitor.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p184_fig01_13112026.png)

**FIGURE 7.7** An ac source connected to a capacitor.

When the capacitor is connected to an ac source, as in Fig. 7.7, it limits or regulates the current, but does not completely prevent the flow of charge. The capacitor is alternately charged and discharged as the current reverses each half cycle. Let *q* be the charge on the capacitor at any time *t*. The instantaneous voltage *v* across the capacitor is

$$
v = \frac{q}{C} \tag{7.15}
$$

From the Kirchhoff’s loop rule, the voltage across the source and the capacitor are equal,

$$
v_m \sin \omega t = \frac{q}{C}
$$

To find the current, we use the relation $\displaystyle i = \frac{\mathrm{d}q}{\mathrm{d}t}$

$$
i = \frac{\mathrm{d}}{\mathrm{d}t}\left(v_m C \sin \omega t\right) = \omega C v_m \cos(\omega t)
$$

Using the relation, $\displaystyle \cos(\omega t) = \sin\left(\omega t + \frac{\pi}{2}\right)$, we have

$$
i = i_m \sin\left(\omega t + \frac{\pi}{2}\right) \tag{7.16}
$$

where the amplitude of the oscillating current is iₘ = ωCvₘ. We can rewrite it as

$$
i_m = \frac{v_m}{(1 / \omega C)}
$$

Comparing it to iₘ= vₘ/R for a purely resistive circuit, we find that (1/ω*C*) plays the role of resistance. It is called *capacitive reactance* and is denoted by *X<sub>c</sub>*,

$$
X_c = 1/\omega C \tag{7.17}
$$

so that the amplitude of the current is

$$
i_m = \frac{v_m}{X_C} \tag{7.18}
$$

The dimension of capacitive reactance is the same as that of resistance and its SI unit is ohm (Ω). The capacitive reactance limits the amplitude of the current in a purely capacitive circuit in the same way as the resistance limits the current in a purely resistive circuit. But it is inversely proportional to the frequency and the capacitance.

![FIGURE 7.8 (a) A Phasor diagram for the circuit in Fig. 7.7. (b) Graph of v and i versus ωt.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p185_fig01_13112026.png)

**FIGURE 7.8** (a) A Phasor diagram for the circuit in Fig. 7.7. (b) Graph of *v* and *i* versus ω*t*.

A comparison of Eq. (7.16) with the equation of source voltage, Eq. (7.1) shows that the current is π/2 ahead of voltage. Figure 7.8(a) shows the phasor diagram at an instant *t*₁. Here the current phasor **I** is π/2 ahead of the voltage phasor **V** as they rotate counterclockwise. Figure 7.8(b) shows the variation of voltage and current with time. We see that the current reaches its maximum value earlier than the voltage by one-fourth of a period.

The instantaneous power supplied to the capacitor is

$$
p_c = i\,v = i_m \cos(\omega t) v_m \sin(\omega t) \\ = i_m v_m \cos(\omega t) \sin(\omega t) \\ = \frac{i_m v_m}{2} \sin(2\omega t) \tag{7.19}
$$

So, as in the case of an inductor, the average power

$$
P_C = \left\langle \frac{i_m v_m}{2} \sin(2\omega t) \right\rangle = \frac{i_m v_m}{2} \langle \sin(2\omega t) \rangle = 0
$$

since <sin (2ω*t*)> = 0 over a complete cycle.

Thus, we see that in the case of an inductor, the current lags the voltage by π/2 and in the case of a capacitor, the current leads the voltage by π/2.

**Example 7.3** A lamp is connected in series with a capacitor. Predict your observations for dc and ac connections. What happens in each case if the capacitance of the capacitor is reduced? **Solution** When a dc source is connected to a capacitor, the capacitor gets charged and after charging no current flows in the circuit and the lamp will not glow. There will be no change even if *C* is reduced. With ac source, the capacitor offers capacitative reactance (1/ω*C*) and the current flows in the circuit. Consequently, the lamp will shine. Reducing *C* will increase reactance and the lamp will shine less brightly than before.

 **Example 7.3**

**Example 7.4** A 15.0 µF capacitor is connected to a 220 V, 50 Hz source. Find the capacitive reactance and the current (rms and peak) in the circuit. If the frequency is doubled, what happens to the capacitive reactance and the current? **Solution** The capacitive reactance is

 **Example 7.4**

$$
X_C = \frac{1}{2 \pi \nu C} = \frac{1}{2\pi (50 \mathrm{Hz})(15.0 \times 10^{-6} \mathrm{F})} = 212 \, \Omega
$$

The rms current is

$$
I = \frac{V}{X_C} = \frac{220\,\text{V}}{212\ \Omega} = 1.04\,\text{A}
$$

The peak current is

$$
i_m = \sqrt{2}I = (1.41)(1.04\,A) = 1.47\,A
$$

 **Example 7.4**

This current oscillates between +1.47A and –1.47 A, and is ahead of the voltage by π/2.

If the frequency is doubled, the capacitive reactance is halved and consequently, the current is doubled.

**Example 7.5** A light bulb and an open coil inductor are connected to an ac source through a key as shown in Fig. 7.9.

![FIGURE 7.9](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p186_fig01_13112026.png)

**FIGURE 7.9**

The switch is closed and after sometime, an iron rod is inserted into the interior of the inductor. The glow of the light bulb (a) increases; (b) decreases; (c) is unchanged, as the iron rod is inserted. Give your answer with reasons.

**Solution** As the iron rod is inserted, the magnetic field inside the coil magnetizes the iron increasing the magnetic field inside it. Hence, the inductance of the coil increases. Consequently, the inductive reactance of the coil increases. As a result, a larger fraction of the applied ac voltage appears across the inductor, leaving less voltage across the bulb. Therefore, the glow of the light bulb decreases.

 **Example 7.5**

## 7.6 AC Voltage Applied to a Series LCR Circuit

Figure 7.10 shows a series LCR circuit connected to an ac source ε. As usual, we take the voltage of the source to be *v = v*ₘ sin ω*t*.

If *q* is the charge on the capacitor and *i* the current, at time *t*, we have, from Kirchhoff’s loop rule:

![FIGURE 7.10 A series LCR circuit connected to an ac source.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p186_fig02_13112026.png)

**FIGURE 7.10** A series *LCR* circuit connected to an ac source.

$$
L \frac{\mathrm{d}i}{\mathrm{d}t} + i R + \frac{q}{C} = v \tag{7.20}
$$

We want to determine the instantaneous current *i* and its phase relationship to the applied alternating voltage *v*. We shall solve this problem by two methods. First, we use the technique of phasors and in the second method, we solve Eq. (7.20) analytically to obtain the time–dependence of *i*.

### 7.6.1 Phasor-diagram solution

From the circuit shown in Fig. 7.10, we see that the resistor, inductor and capacitor are in series. Therefore, the ac current in each element is the same at any time, having the same amplitude and phase. Let it be

$$
i = i_m \sin(\omega t+\phi) \tag{7.21}
$$

where φ is the phase difference between the voltage across the source and the current in the circuit. On the basis of what we have learnt in the previous sections, we shall construct a phasor diagram for the present case.

Let **I** be the phasor representing the current in the circuit as given by Eq. (7.21). Further, let **V<sub>L</sub>**, **V<sub>R</sub>**, **V<sub>C</sub>**, and **V** represent the voltage across the inductor, resistor, capacitor and the source, respectively. From previous section, we know that **V<sub>R</sub>** is parallel to **I, V<sub>C</sub>** is π/2 behind **I** and **V<sub>L</sub>** is π/2 ahead of **I. V<sub>L</sub>**, **V<sub>R</sub>**, **V<sub>C</sub>** and **I** are shown in Fig. 7.11(a) with apppropriate phase-relations.

![FIGURE 7.11 (a) Relation between the phasors VL, VR, VC, and I, (b) Relation between the phasors VL, VR, and (VL + VC) for the circuit in Fig. 7.10.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p187_fig01_13112026.png)

**FIGURE 7.11** (a) Relation between the phasors **V**<sub>L</sub>, **V**<sub>R</sub>, **V**<sub>C</sub>, and *I*, (b) Relation between the phasors **V**<sub>L</sub>, **V**<sub>R</sub>, and (**V**<sub>L</sub> + **V**<sub>C</sub>) for the circuit in Fig. 7.10.

The length of these phasors or the amplitude of **V<sub>R</sub>**, **V<sub>C</sub>** and **V<sub>L</sub>** are:

$$
v_{Rm} = i_m R, \; v_{Cm} = i_m X_C, \; v_{Lm} = i_m X_L \tag{7.22}
$$

The voltage Equation (7.20) for the circuit can be written as

$$
v_{L} + v_{R} + v_{C} = v \tag{7.23}
$$

The phasor relation whose vertical component gives the above equation is

$$
\mathbf{V}_{\mathbf{L}} + \mathbf{V}_{\mathbf{R}} + \mathbf{V}_{\mathbf{C}} = \mathbf{V} \tag{7.24}
$$

This relation is represented in Fig. 7.11(b). Since **Vc** and **V<sub>L</sub>** are always along the same line and in opposite directions, they can be combined into a single phasor (**V<sub>C</sub>** + **V<sub>L</sub>**) which has a magnitude |vCm – v*<sub>Lm</sub>*|. Since **V** is represented as the hypotenuse of a right-triangle whose sides are **V<sub>R</sub>** and (**V<sub>C</sub>** + **V<sub>L</sub>**), the pythagorean theorem gives:

$$
v_m^2 = v_{Rm}^2 + \left(v_{Cm} - v_{Lm}\right)^2
$$

Substituting the values of *v<sub>Rm</sub>*, *v<sub>Cm</sub>*, and *v<sub>Lm</sub>* from Eq. (7.22) into the above equation, we have

$$
v_m^2 = (i_m R)^2 + (i_m X_C - i_m X_L)^2 \\ = i_m^2 \left[ R^2 + (X_C - X_L)^2 \right]
$$

$$
\text{or, } i_m = \frac{v_m}{\sqrt{R^2 + (X_C - X_L)^2}} \tag{7.25}
$$

By analogy to the resistance in a circuit, we introduce the *impedance Z* in an ac circuit:

$$
i_m = \frac{v_m}{Z} \tag{7.25}
$$

$$
\text{where } Z = \sqrt{R^2 + (X_C - X_L)^2} \tag{7.26}
$$

![FIGURE 7.12 Impedance diagram.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p188_fig01_13112026.png)

**FIGURE 7.12** Impedance diagram.

Since phasor **I** is always parallel to phasor **V<sub>R</sub>**, the phase angle φ is the angle between **V<sub>R</sub>** and **V** and can be determined from Fig. 7.12:

$$
\tan \phi = \frac{v_{Cm} - v_{Lm}}{v_{Rm}}
$$

Using Eq. (7.22), we have

$$
\tan \phi = \frac{X_C - X_L}{R} \tag{7.27}
$$

Equations (7.26) and (7.27) are graphically shown in Fig. (7.12). This is called *Impedance diagram* which is a right-triangle with *Z* as its hypotenuse.

Equation 7.25(a) gives the amplitude of the current and Eq. (7.27) gives the phase angle. With these, Eq. (7.21) is completely specified.

If *X<sub>C</sub>* > *X<sub>L</sub>*, φ is positive and the circuit is predominantly capacitive. Consequently, the current in the circuit leads the source voltage. If *Xc* < *X<sub>L</sub>*, φ is negative and the circuit is predominantly inductive. Consequently, the current in the circuit lags the source voltage.

Figure 7.13 shows the phasor diagram and variation of *v* and *i* with ω *t* for the case *X<sub>C</sub>* > *X<sub>L</sub>*.

Thus, we have obtained the amplitude and phase of current for an *LCR* series circuit using the technique of phasors. But this method of analysing ac circuits suffers from certain disadvantages. First, the phasor diagram say nothing about the initial condition. One can take any arbitrary value of *t* (say, *t*₁, as done throughout this chapter) and draw different phasors which show the relative angle between different phasors. The solution so obtained is called the *steady-state solution*. This is not a general solution. Additionally, we do have a *transient solution* which exists even for *v* = 0. The general solution is the sum of the transient solution and the steady-state solution. After a sufficiently long time, the effects of the transient solution die out and the behaviour of the circuit is described by the steady-state solution.

![FIGURE 7.13 (a) Phasor diagram of V and I.
(b) Graphs of v and i versus ω t for a series LCR circuit where XC > XL.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p188_fig02_13112026.png)

**FIGURE 7.13** (a) Phasor diagram of **V** and **I**.
(b) Graphs of *v* and *i* versus ω *t* for a series *LCR* circuit where *X<sub>C</sub>* > *X<sub>L</sub>*.

### 7.6.2 Resonance

An interesting characteristic of the series *RLC* circuit is the phenomenon of resonance. The phenomenon of resonance is common among systems that have a tendency to oscillate at a particular frequency. This frequency is called the system’s *natural frequency*. If such a system is driven by an energy source at a frequency that is near the natural frequency, the amplitude of oscillation is found to be large. A familiar example of this phenomenon is a child on a swing. The swing has a natural frequency for swinging back and forth like a pendulum. If the child pulls on the rope at regular intervals and the frequency of the pulls is almost the same as the frequency of swinging, the amplitude of the swinging will be large.

For an *RLC* circuit driven with voltage of amplitude vₘ and frequency ω, we found that the current amplitude is given by

$$
i_m = \frac{v_m}{Z} = \frac{v_m}{\sqrt{R^2 + (X_C - X_L)^2}}
$$

with *X<sub>c</sub>* = 1/ω*C* and *X<sub>L</sub>* = ω*L*. So if ω is varied, then at a particular frequency ω₀, X*<sub>c</sub>* = *X<sub>L</sub>*, and the impedance is minimum

$$
\left(Z = \sqrt{R^{2} + 0^{2}} = R\right)
$$

This frequency is called the *resonant frequency*:

$$
X_{c} = X_{L} \text{ or } \frac{1}{\omega_{0} C} = \omega_{0} L \\ \text{or } \omega_{0} = \frac{1}{\sqrt{LC}} \tag{7.28}
$$

![FIGURE 7.14 Variation of iₘ with ω for two cases: (i) R = 100 Ω, (ii) R = 200 Ω, L = 1.00 mH.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p189_fig01_13112026.png)

**FIGURE 7.14** Variation of iₘ with ω for two cases: (i) *R =* 100 Ω, (ii) *R =* 200 Ω, *L =* 1.00 mH.

At resonant frequency, the current amplitude is maximum; iₘ = vₘ/R.

Figure 7.16 shows the variation of iₘ with ω in a RLC series circuit with L = 1.00 mH, C = 1.00 nF for two values of R: (*i*) *R* = 100 Ω and (ii) *R* = 200 Ω. For the source applied vₘ = 100 V. ω₀ for this case is 1/√LC = 1.00×10⁶ rad/s.

![FIGURE 7.16 Two arrangements for winding of primary and secondary coil in a transformer: (a) two coils on top of each other, (b) two coils on separate limbs of the core.](https://d30lmobgrc5gb8.cloudfront.net/general/20112026/ncert/2026-27/PHY12L/ch07/p194_fig01-330a9ba2_20112026.png)

**FIGURE 7.16** Two arrangements for winding of primary and secondary coil in a transformer: (a) two coils on top of each other, (b) two coils on separate limbs of the core.

We see that the current amplitude is maximum at the resonant frequency. Since iₘ = vₘ / R at resonance, the current amplitude for case (*i*) is twice to that for case (ii).

Resonant circuits have a variety of applications, for example, in the tuning mechanism of a radio or a TV set. The antenna of a radio accepts signals from many broadcasting stations. The signals picked up in the antenna acts as a source in the tuning circuit of the radio, so the circuit can be driven at many frequencies. But to hear one particular radio station, we tune the radio. In tuning, we vary the capacitance of a capacitor in the tuning circuit such that the resonant frequency of the circuit becomes nearly equal to the frequency of the radio signal received. When this happens, the amplitude of the current with the frequency of the signal of the particular radio station in the circuit is maximum.

*It is important to note that resonance phenomenon is exhibited by a circuit only if both L and C are present in the circuit. Only then do the voltages across L and C cancel each other (both being out of phase) and the current amplitude is v*ₘ*/R, the total source voltage appearing across R. This means that we cannot have resonance in a RL or RC circuit*.

**Example 7.6** A resistor of 200 Ω and a capacitor of 15.0 µF are connected in series to a 220 V, 50 Hz ac source. (a) Calculate the current in the circuit; (b) Calculate the voltage (rms) across the resistor and the capacitor. Is the algebraic sum of these voltages more than the source voltage? If yes, resolve the paradox.

**Solution** Given

$$
R = 200\,\Omega,\ C = 15.0\,\mu\mathrm{F} = 15.0 \times 10^{-6}\,\mathrm{F} \\ V = 220\,\mathrm{V},\ \nu = 50\,\mathrm{Hz}
$$

(a) In order to calculate the current, we need the impedance of the circuit. It is

$$
\begin{aligned} Z &= \sqrt{R^2 + X_C^2} = \sqrt{R^2 + (2\pi \nu C)^{-2}} \\[7pt] &= \sqrt{(200\,\Omega)^2 + (2 \times 3.14 \times 50 \times 15.0 \times 10^{-6}\,\mathrm{F})^{-2}} \\[7pt] &= \sqrt{(200\,\Omega)^2 + (212.3\,\Omega)^2} \\[7pt] &= 291.67\,\Omega \end{aligned}
$$

Therefore, the current in the circuit is

$$
I = \frac{V}{Z} = \frac{220\,\text{V}}{291.5\,\Omega} = 0.755\,\text{A}
$$

- (b) Since the current is the same throughout the circuit, we have

$$
V_R = I R = (0.755\,\mathrm{A})(200\,\Omega) = 151\,\mathrm{V} \\ V_C = I X_C = (0.755\,\mathrm{A})(212.3\,\Omega) = 160.3\,\mathrm{V}
$$

The algebraic sum of the two voltages, *V<sub>R</sub>* and *V<sub>C</sub>* is 311.3 V which is more than the source voltage of 220 V. How to resolve this paradox? As you have learnt in the text, the two voltages are not in the same phase. Therefore, *they cannot be added like ordinary numbers*. The two voltages are out of phase by ninety degrees. Therefore, the total of these voltages must be obtained using the Pythagorean theorem:

 **Example 7.6**

$$
V_{R+C} = \sqrt{V_R^2 + V_C^2} \\ = 220 \text{ V}
$$

Thus, if the phase difference between two voltages is properly taken into account, the total voltage across the resistor and the capacitor is equal to the voltage of the source.

## 7.7 Power in AC Circuit: The Power Factor

We have seen that a voltage *v = v*ₘ sinω*t* applied to a series *RLC* circuit drives a current in the circuit given by *i* = iₘ sin(ω*t* + φ) where

$$
i_m = \frac{v_m}{Z} \quad \text{and} \quad \phi = \tan^{-1}\left(\frac{X_C - X_L}{R}\right)
$$

Therefore, the instantaneous power *p* supplied by the source is

$$
p = v\, i = \left(v_m \sin \omega t\right) \times \left[i_m \sin(\omega t + \phi)\right] \\ = \frac{v_m i_m}{2}\left[\cos \phi - \cos(2\omega t + \phi)\right] \tag{7.29}
$$

The average power over a cycle is given by the average of the two terms in R.H.S. of Eq. (7.29). It is only the second term which is time-dependent. Its average is zero (the positive half of the cosine cancels the negative half). Therefore,

$$
P = \frac{v_m i_m}{2} \cos \phi = \frac{v_m}{\sqrt{2}} \frac{i_m}{\sqrt{2}} \cos \phi \\ = V I \cos \phi \tag{7.30}
$$

This can also be written as,

$$
P = I^2 Z \cos \phi \tag{7.30}
$$

So, the average power dissipated depends not only on the voltage and current but also on the cosine of the phase angle φ between them. The quantity cosφ is called the *power factor*. Let us discuss the following cases:

**Case (i)** *Resistive circuit*: If the circuit contains only pure R, it is called *resistive*. In that case φ = 0, cos φ = 1. There is maximum power dissipation.

**Case (ii)** *Purely inductive or capacitive circuit*: If the circuit contains only an inductor or capacitor, we know that the phase difference between voltage and current is π/2. Therefore, cos φ = 0, and no power is dissipated even though a current is flowing in the circuit. This current is sometimes referred to as *wattless current*.

**Case (iii)** *LCR series circuit*: In an LCR series circuit, power dissipated is given by Eq. (7.30) where φ = tan⁻¹ (X<sub>c</sub> – X<sub>L</sub> )/ R. So, φ may be non-zero in a RL or RC or RCL circuit. Even in such cases, power is dissipated only in the resistor.

**Case (iv)** *Power dissipated at resonance in LCR circuit*: At resonance X<sub>c</sub> – X<sub>L</sub>= 0, and φ = 0. Therefore, cosφ = 1 and P = I²Z = I² R. That is, maximum power is dissipated in a circuit (through R) at resonance.

**Example 7.7 (a) For circuits used for transporting electric power, a** low power factor implies large power loss in transmission. Explain. (b) Power factor can often be improved by the use of a capacitor of appropriate capacitance in the circuit. Explain. **Solution (a) We know that** P = I V cosφ where cosφ is the power factor. To supply a given power at a given voltage, if cosφ is small, we have to increase current accordingly. But this will lead to large power loss (I²R) in transmission. (b)Suppose in a circuit, current I lags the voltage by an angle φ. Then power factor cosφ =R/Z. We can improve the power factor (tending to 1) by making Z tend to R. Let us understand, with the help of a phasor diagram (Fig. 7.15)

 **E XAMPLE 7.7**

![FIGURE 7.15](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p192_fig01_13112026.png)

**FIGURE 7.15**

how this can be achieved. Let us resolve **I** into two components. Iₚ along the applied voltage **V** and **I***<sub>q</sub>* perpendicular to the applied voltage. **I***<sub>q</sub>* as you have learnt in Section 7.7, is called the wattless component since corresponding to this component of current, there is no power loss. Iₚ is known as the power component because it is in phase with the voltage and corresponds to power loss in the circuit.

 **Example 7.7**

It’s clear from this analysis that if we want to improve power factor, we must completely neutralize the lagging wattless current **I**<sub>q</sub> by an equal leading wattless current **I**′<sub>q</sub>. This can be done by connecting a capacitor of appropriate value in parallel so that **I**<sub>q</sub> and **I**′<sub>q</sub> cancel each other and *P* is effectively Iₚ *V*.

**Example 7.8** A sinusoidal voltage of peak value 283 V and frequency 50 Hz is applied to a series *LCR* circuit in which R = 3 Ω, *L* = 25.48 mH, and C = 796 μF. Find (a) the impedance of the circuit; (b) the phase difference between the voltage across the source and the current; (c) the power dissipated in the circuit; and (d) the power factor.

**Solution** (a) To find the impedance of the circuit, we first calculate *X*<sub>L</sub> and *X*<sub>C</sub>.

$$
X_L = 2 \pi \nu L \\ = 2 \times 3.14 \times 50 \times 25.48 \times 10^{-3} \Omega = 8 \Omega
$$

$$
X_C = \frac{1}{2 \pi \nu C} \\ = \frac{1}{2 \times 3.14 \times 50 \times 796 \times 10^{-6}} = 4 \Omega
$$

Therefore,

$$
Z = \sqrt{R^2 + (X_L - X_C)^2} = \sqrt{3^2 + (8-4)^2} \\ = 5\ \Omega
$$

 **Example 7.8**

(b) Phase difference, $\displaystyle \phi = \tan^{-1}\frac{X_C - X_L}{R}$

$$
= \tan^{-1}\left(\frac{4-8}{3}\right) = -53.1^{\circ}
$$

Since ϕ is negative, the current in the circuit lags the voltage across the source. (c) The power dissipated in the circuit is

$$
P = I^{2} R \\ \text{Now, } I = \frac{i_m}{\sqrt{2}} = \frac{1}{\sqrt{2}} \left( \frac{283}{5} \right) = 40 \mathrm{A} \\ \text{Therefore, } P = (40 \mathrm{A})^{2} \times 3 \, \Omega = 4800 \, \mathrm{W}
$$

 **Example 7.8**

(d) Power factor = cos ϕ = cos(–53.1°) = 0.6

**Example 7.9** Suppose the frequency of the source in the previous example can be varied. (a) What is the frequency of the source at which resonance occurs? (b) Calculate the impedance, the current, and the power dissipated at the resonant condition.

- **Solution**
- (a) The frequency at which the resonance occurs is

$$
\omega_0 = \frac{1}{\sqrt{LC}} = \frac{1}{\sqrt{25.48 \times 10^{-3} \times 796 \times 10^{-6}}} \\ = 222.1 \, \mathrm{rad/s} \\ \nu_r = \frac{\omega_0}{2\pi} = \frac{221.1}{2 \times 3.14} \mathrm{Hz} = 35.4 \mathrm{Hz}
$$

- (b) The impedance *Z* at resonant condition is equal to the resistance:

$$
Z = R = 3\,\Omega
$$

The rms current at resonance is

$$
= \frac{V}{Z} = \frac{V}{R} = \left(\frac{283}{\sqrt{2}}\right)\frac{1}{3} = 66.7\mathrm{A}
$$

 **Example 7.9**

The power dissipated at resonance is

$$
P = I^2 \times R = (66.7)^2 \times 3 = 13.35 \text{ kW}
$$

You can see that in the present case, power dissipated at resonance is more than the power dissipated in Example 7.8.

**Example 7.10** At an airport, a person is made to walk through the doorway of a metal detector, for security reasons. If she/he is carrying anything made of metal, the metal detector emits a sound. On what principle does this detector work?

**Solution** The metal detector works on the principle of resonance in ac circuits. When you walk through a metal detector, you are, in fact, walking through a coil of many turns. The coil is connected to a capacitor tuned so that the circuit is in resonance. When you walk through with metal in your pocket, the impedance of the circuit changes – resulting in significant change in current in the circuit. This change in current is detected and the electronic circuitry causes a sound to be emitted as an alarm.

 **Example 7.10**

## 7.8 Transformers

For many purposes, it is necessary to change (or transform) an alternating voltage from one to another of greater or smaller value. This is done with a device called *transformer* using the principle of mutual induction.

A transformer consists of two sets of coils, insulated from each other. They are wound on a soft-iron core, either one on top of the other as in Fig. 7.16(a) or on separate limbs of the core as in Fig. 7.16(b). One of the coils called the *primary coil* has Nₚ turns. The other coil is called the *secondary coil*; it has Nₛ turns. Often the primary coil is the input coil and the secondary coil is the output coil of the transformer.

When an alternating voltage is applied to the primary, the resulting current produces an alternating magnetic flux which links the secondary and induces an emf in it. The value of this emf depends on the number of turns in the secondary. We consider an ideal transformer in which the primary has negligible resistance and all the flux in the core links both primary and secondary windings. Let φ be the flux in each turn in the core at time *t* due to current in the primary when a voltage vₚ is applied to it.

Then the induced emf or voltage εₛ, in the secondary with Nₛ turns is

$$
\varepsilon_s = -N_s \frac{\mathrm{d}\phi}{\mathrm{d}t} \tag{7.31}
$$

The alternating flux φ also induces an emf, called back emf in the primary. This is

$$
\varepsilon_p = -N_p \frac{\mathrm{d}\phi}{\mathrm{d}t} \tag{7.32}
$$

But εₚ = vₚ. If this were not so, the primary current would be infinite since the primary has zero resistance (as assumed). If the secondary is an open circuit or the current taken from it is small, then to a good approximation

$$
\varepsilon_s = v_s
$$

where vₛ is the voltage across the secondary. Therefore, Eqs. (7.31) and (7.32) can be written as

$$
v_s = -N_s \frac{d\phi}{dt} \tag{7.31}
$$

$$
v_p = -N_p \frac{d\phi}{dt} \tag{7.32}
$$

From Eqs. [7.31 (a)] and [7.32 (a)], we have

$$
\frac{v_s}{v_p} = \frac{N_s}{N_p} \tag{7.33}
$$

Note that the above relation has been obtained using three assumptions: (i) the primary resistance and current are small; (ii) the same flux links both the primary and the secondary as very little flux escapes from the core, and (iii) the secondary current is small.

If the transformer is assumed to be 100% efficient (no energy losses), the power input is equal to the power output, and since *p* = *i v*,

$$
i_p v_p = i_s v_s \tag{7.34}
$$

Although some energy is always lost, this is a good approximation, since a well designed transformer may have an efficiency of more than 95%. Combining Eqs. (7.33) and (7.34), we have

$$
\frac{i_p}{i_s} = \frac{v_s}{v_p} = \frac{N_s}{N_p} \tag{7.35}
$$

Since *i* and *v* both oscillate with the same frequency as the ac source, Eq. (7.35) also gives the ratio of the amplitudes or rms values of corresponding quantities.

Now, we can see how a transformer affects the voltage and current. We have:

$$
V_s = \left( \frac{N_s}{N_p} \right) V_p \quad \text{and} \quad I_s = \left( \frac{N_p}{N_s} \right) I_p \tag{7.36}
$$

That is, if the secondary coil has a greater number of turns than the primary (Nₛ > Nₚ), the voltage is stepped up (Vₛ > Vₚ). This type of arrangement is called a *step-up transformer*. However, in this arrangement, there is less current in the secondary than in the primary (Nₚ/Nₛ < 1 and Iₛ < Iₚ). For example, if the primary coil of a transformer has 100 turns and the secondary has 200 turns, Nₛ/Nₚ = 2 and Nₚ/Nₛ=1/2. Thus, a 220V input at 10A will step-up to 440 V output at 5.0 A.

If the secondary coil has less turns than the primary (Nₛ < Nₚ), we have a *step-down transformer*. In this case, Vₛ < Vₚ and Iₛ > Iₚ. That is, the voltage is stepped down, or reduced, and the current is increased.

The equations obtained above apply to ideal transformers (without any energy losses). But in actual transformers, small energy losses do occur due to the following reasons:

- (i) *Flux Leakage*: There is always some flux leakage; that is, not all of the flux due to primary passes through the secondary due to poor

- design of the core or the air gaps in the core. It can be reduced by winding the primary and secondary coils one over the other.
- (ii) *Resistance of the windings*: The wire used for the windings has some resistance and so, energy is lost due to heat produced in the wire (*I*²R). In high current, low voltage windings, these are minimised by using thick wire.
- (iii) *Eddy currents*: The alternating magnetic flux induces eddy currents in the iron core and causes heating. The effect is reduced by using a laminated core.
- (iv) *Hysteresis*: The magnetisation of the core is repeatedly reversed by the alternating magnetic field. The resulting expenditure of energy in the core appears as heat and is kept to a minimum by using a magnetic material which has a low hysteresis loss.

The large scale transmission and distribution of electrical energy over long distances is done with the use of transformers. The voltage output of the generator is stepped-up (so that current is reduced and consequently, the *I*²*R* loss is cut down). It is then transmitted over long distances to an area sub-station near the consumers. There the voltage is stepped down. It is further stepped down at distributing sub-stations and utility poles before a power supply of 240 V reaches our homes.

## Summary

1. An alternating voltage $v = v_m \sin \omega t$ applied to a resistor *R* drives a current *i* = iₘ sinωt in the resistor, $\displaystyle i_m = \frac{v_m}{R}$. The current is in phase with the applied voltage.
2. For an alternating current *i* = iₘ sin ω*t* passing through a resistor *R*, the average power loss *P* (averaged over a cycle) due to joule heating is ( 1/2 )*i*ₘ²R. To express it in the same form as the dc power (*P* = *I*²R), a special value of current is used. It is called *root mean square* (rms) *current* and is donoted by *I*:

$$
I = \frac{i_m}{\sqrt{2}} = 0.707\, i_m
$$

Similarly, the *rms voltage* is defined by

$$
V = \frac{v_m}{\sqrt{2}} = 0.707\, v_m
$$

We have *P = IV = I*²*R* 3. An ac voltage *v* = vₘ sin ω*t* applied to a pure inductor *L*, drives a current in the inductor *i = i*ₘ sin (ω*t* – π/2), where iₘ = vₘ/X*<sub>L</sub>*. X<sub>L</sub> = ω*L* is called *inductive reactance*. The current in the inductor lags the voltage by π/2. The average power supplied to an inductor over one complete cycle is zero.

4. An ac voltage *v* = vₘ sinω*t* applied to a capacitor drives a current in the capacitor: *i = i*ₘ sin (ω*t* + π/2). Here,

$\displaystyle i_m = \frac{v_m}{X_C},\; X_C = \frac{1}{\omega C}$ is called *capacitive reactance*.

The current through the capacitor is π/2 ahead of the applied voltage. As in the case of inductor, the average power supplied to a capacitor over one complete cycle is zero.

5. For a series *RLC* circuit driven by voltage *v = v*ₘ sin ω*t*, the current is given by *i = i*ₘ sin (ω*t* + ϕ)

$$
\text{where}\quad i_m = \frac{v_m}{\sqrt{R^2 + \left(X_C - X_L\right)^2}}
$$

$$
\text{and } \phi = \tan^{-1} \frac{X_C - X_L}{R}
$$

$\displaystyle Z = \sqrt{R^2 + \left(X_C - X_L\right)^2}$ is called the *impedance* of the circuit.

The average power loss over a complete cycle is given by *P* = *V I* cosϕ The term cosϕ is called the *power factor*.

6. In a purely inductive or capacitive circuit, cosϕ = 0 and no power is dissipated even though a current is flowing in the circuit. In such cases, current is referred to as a *wattless current*.

7. The phase relationship between current and voltage in an ac circuit can be shown conveniently by representing voltage and current by rotating vectors called *phasors*. A phasor is a vector which rotates about the origin with angular speed ω. The magnitude of a phasor represents the amplitude or peak value of the quantity (voltage or current) represented by the phasor.

The analysis of an ac circuit is facilitated by the use of a phasor diagram.

8. A transformer consists of an iron core on which are bound a primary coil of Nₚ turns and a secondary coil of Nₛ turns. If the primary coil is connected to an ac source, the primary and secondary voltages are related by

$$
V_s = \left( \frac{N_s}{N_p} \right) V_p
$$

and the currents are related by

$$
I_s = \left(\frac{N_p}{N_s}\right) I_p
$$

If the secondary coil has a greater number of turns than the primary, the voltage is stepped-up (Vₛ > Vₚ). This type of arrangement is called a *step-up transformer*. If the secondary coil has turns less than the primary, we have a *step-down transformer*.

| Physical quantity | Symbol | Dimensions | Unit | Remarks |
| --- | --- | --- | --- | --- |
| rms voltage | $V$ | $[\mathrm{M\,L^{2}T^{-3}A^{-1}}]$ | V | $V = \frac{v_m}{\sqrt{2}}$, $v_m$ is the amplitude of the ac voltage. |
| rms current | $I$ | [A] | A | $I = \frac{i_m}{\sqrt{2}}$, $i_m$ is the amplitude of the ac current. |
| Reactance: |  |  |  |  |
| Inductive | $X_{\mathrm{L}}$ | $[\mathrm{M\,L^{2}T^{-3}A^{-2}}]$ |  | $X_{\mathrm{L}} = \omega L$ |
| Capacitive | $X_{\mathrm{C}}$ | $[\mathrm{M\,L^{2}T^{-3}A^{-2}}]$ |  | $X_{\mathrm{C}} = 1/\omega C$ |
| Impedance | $Z$ | $[\mathrm{M\,L^{2}T^{-3}A^{-2}}]$ |  | Depends on elements present in the circuit. |
| Resonant frequency | $\omega_{\mathrm{r}}$ or $\omega_{0}$ | $[\mathrm{T^{-1}}]$ | Hz | $\omega_{0} = \frac{1}{\sqrt{LC}}$ for a series $*RLC*$ circuit |
| Quality factor | $Q$ | Dimensionless |  | $Q = \frac{\omega_0 L}{R} = \frac{1}{\omega_0 C R}$ for a series $*RLC*$ circuit. |
| Power factor |  | Dimensionless |  | $= \cos\phi$, $\phi$ is the phase difference between voltage applied and current in the circuit. |

### POINTS TO PONDER

1. When a value is given for ac voltage or current, it is ordinarily the rms value. The voltage across the terminals of an outlet in your room is normally 240 V. This refers to the *rms* value of the voltage. The amplitude of this voltage is vₘ = √2*V* = √2(240) = 340 V
2. The power rating of an element used in ac circuits refers to its average power rating.
3. The power consumed in an ac circuit is never negative.
4. Both alternating current and direct current are measured in amperes. But how is the ampere defined for an alternating current? It cannot be derived from the mutual attraction of two parallel wires carrying ac currents, as the dc ampere is derived. An ac current changes direction

with the source frequency and the attractive force would average to zero. Thus, the ac ampere must be defined in terms of some property that is independent of the direction of the current. Joule heating is such a property, and there is one ampere of *rms* value of alternating current in a circuit if the current produces the same average heating effect as one ampere of dc current would produce under the same conditions.

5. In an ac circuit, while adding voltages across different elements, one should take care of their phases properly. For example, if *V<sub>R</sub>* and *V<sub>C</sub>* are voltages across *R* and *C*, respectively in an *RC* circuit, then the total voltage across *RC* combination is $\displaystyle V_{RC} = \sqrt{V_R^2 + V_C^2}$ and not

*Vr* *+ V<sub>C</sub>* since *V<sub>C</sub>* is π/2 out of phase of *V<sub>R</sub>*.

6. Though in a phasor diagram, voltage and current are represented by vectors, these quantities are not really vectors themselves. They are scalar quantities. It so happens that the amplitudes and phases of harmonically varying scalars combine mathematically in the same way as do the projections of rotating vectors of corresponding magnitudes and directions. The ‘rotating vectors’ that represent harmonically varying scalar quantities are introduced only to provide us with a simple way of adding these quantities using a rule that we already know as the law of vector addition.
7. There are no power losses associated with pure capacitances and pure inductances in an ac circuit. The only element that dissipates energy in an ac circuit is the resistive element.
8. In a *RLC* circuit, resonance phenomenon occur when *X<sub>L</sub>* *= X<sub>C</sub>* or $\displaystyle \omega_0 = \frac{1}{\sqrt{LC}}$. For resonance to occur, the presence of both *L* and C elements in the circuit is a must. With only one of these (*L* or *C*) elements, there is no possibility of voltage cancellation and hence, no resonance is possible.
9. The power factor in a *RLC* circuit is a measure of how close the circuit is to expending the maximum power.
10. In generators and motors, the roles of input and output are reversed. In a motor, electric energy is the input and mechanical energy is the output. In a generator, mechanical energy is the input and electric energy is the output. Both devices simply transform energy from one form to another.
11. A transformer (step-up) changes a low-voltage into a high-voltage. This does not violate the law of conservation of energy. The current is reduced by the same proportion.

## Exercises

**7.1** A 100 Ω resistor is connected to a 220 V, 50 Hz ac supply.

   (a) What is the rms value of current in the circuit?

   (b) What is the net power consumed over a full cycle?

**7.2** (a) The peak voltage of an ac supply is 300 V. What is the rms voltage?
(b) The rms value of current in an ac circuit is 10 A. What is the peak current?

**7.3** A 44 mH inductor is connected to 220 V, 50 Hz ac supply. Determine the rms value of the current in the circuit.

**7.4** A 60 µF capacitor is connected to a 110 V, 60 Hz ac supply. Determine the rms value of the current in the circuit.

**7.5** In Exercises 7.3 and 7.4, what is the net power absorbed by each circuit over a complete cycle. Explain your answer.

**7.6** A charged 30 µF capacitor is connected to a 27 mH inductor. What is the angular frequency of free oscillations of the circuit?

**7.7** A series *LCR* circuit with *R* = 20 Ω, *L* = 1.5 H and *C* = 35 µF is connected to a variable-frequency 200 V ac supply. When the frequency of the supply equals the natural frequency of the circuit, what is the average power transferred to the circuit in one complete cycle?

**7.8** Figure 7.17 shows a series LCR circuit connected to a variable frequency 230 V source. L = 5.0 H, C = 80µF, R = 40 Ω.

   (a) Determine the source frequency which drives the circuit in resonance.

   (b) Obtain the impedance of the circuit and the amplitude of current at the resonating frequency.

   (c) Determine the rms potential drops across the three elements of the circuit. Show that the potential drop across the LC combination is zero at the resonating frequency.

![FIGURE 7.17](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2026-27/PHY12L/ch07/p200_fig01_13112026.png)

**FIGURE 7.17**
