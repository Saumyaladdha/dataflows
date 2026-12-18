# ALTERNATING CURRENT

*Physics · Class 12 · old NCERT · chapter 7 · reprint 2022-23*

*Printed pages 234–268*

## Chapter Seven

## 7.1 Introduction

We have so far considered direct current (dc) sources and circuits with dc sources. These currents do not change direction with time. But voltages and currents that vary with time are very common. The electric mains supply in our homes and offices is a voltage that varies like a sine function with time. Such a voltage is called *alternating voltage* (ac voltage) and the current driven by it in a circuit is called the *alternating current* (ac current)*****. Today, most of the electrical devices we use require ac voltage. This is mainly because most of the electrical energy sold by power companies is transmitted and distributed as alternating current. The main reason for preferring use of ac voltage over dc voltage is that ac voltages can be easily and efficiently converted from one voltage to the other by means of transformers. Further, electrical energy can also be transmitted economically over long distances. AC circuits exhibit characteristics which are exploited in many devices of daily use. For example, whenever we tune our radio to a favourite station, we are taking advantage of a special property of ac circuits – one of many that you will study in this chapter.

**\*** The phrases *ac voltage* and *ac current* are contradictory and redundant, respectively, since they mean, literally, *alternating current voltage* and *alternating current current*. Still, the abbreviation *ac* to designate an electrical quantity displaying simple harmonic time dependance has become so universally accepted that we follow others in its use. Further, *voltage* – another phrase commonly used means potential difference between two points.

## 7.2 AC Voltage Applied to a Resistor

Figure 7.1 shows a resistor connected to a source ε of ac voltage. The symbol for an ac source in a circuit diagram is ∿. We consider a source which produces sinusoidally varying potential difference across its terminals. Let this potential difference, also called ac voltage, be given by

![](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p234_fig01-5b452d41_07122026_e743184e.png)

$$
v = v_m \sin \omega t \tag{7.1}
$$

where vₘ is the amplitude of the oscillating potential difference and ω is its angular frequency.

![FIGURE 7.1 AC voltage applied to a resistor.](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p234_fig02-1046de8b_07122026_032c7f68.png)

**FIGURE 7.1** AC voltage applied to a resistor.

**Nicola Tesla (1856 – 1943)** Serbian-American scientist, inventor and genius. He conceived the idea of the rotating magnetic field, which is the basis of practically all alternating current machinery, and which helped usher in the age of electric power. He also invented among other things the induction motor, the polyphase system of ac power, and the high frequency induction coil (the Tesla coil) used in radio and television sets and other electronic equipment. The SI unit of magnetic field is named in his honour.

**NICOLA TESLA (1856 – 1943)**

To find the value of current through the resistor, we apply Kirchhoff’s loop rule ∑*ε*(t) = 0 (refer to Section 3.13), to the circuit shown in Fig. 7.1 to get

$$
v_m \sin \omega t = i R
$$

$$
\text{or}\qquad i = \frac{v_m}{R} \sin \omega t
$$

Since *R* is a constant, we can write this equation as

$$
i = i_m \sin \omega t \tag{7.2}
$$

where the current amplitude iₘ is given by

![FIGURE 7.2 In a pure resistor, the voltage and current are in phase. The minima, zero and maxima occur at the same respective times.](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p234_fig03_07122026_9ba72cd0.png)

**FIGURE 7.2** In a pure resistor, the voltage and current are in phase. The minima, zero and maxima occur at the same respective times.

$$
i_m = \frac{v_m}{R} \tag{7.3}
$$

Equation (7.3) is Ohm’s law, which for resistors, works equally well for both ac and dc voltages. The voltage across a pure resistor and the current through it, given by Eqs. (7.1) and (7.2) are plotted as a function of time in Fig. 7.2. Note, in particular that both *v* and *i* reach zero, minimum and maximum values at the same time. Clearly, *the voltage* and *current are in phase with each other*.

We see that, like the applied voltage, the current varies sinusoidally and has corresponding positive and negative values during each cycle. Thus, the sum of the instantaneous current values over one complete cycle is zero, and the average current is zero. The fact that the average current is zero, however, does not mean that the average power consumed is zero and that there is no dissipation of electrical energy. As you know, Joule heating is given by *i*²*R* and depends on *i*² (which is always positive whether *i* is positive or negative) and not on *i*. Thus, there is Joule heating and dissipation of electrical energy when an ac current passes through a resistor.

![](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p235_fig01-f6851e63_07122026_a1239964.png)

The instantaneous power dissipated in the resistor is

$$
p = i^2 R = i_m^2 R \sin^2 \omega t \tag{7.4}
$$

The average value of *p* over a cycle is*****

$$
\overline{p} = < i^2 R > = < i_m^2 R \sin^2 \omega t > \tag{7.5}
$$

where the bar over a letter (here, *p*) denotes its average value and <......> denotes taking average of the quantity inside the bracket. Since, *i*ₘ² and R are constants,

**George Westinghouse (1846 – 1914)** A leading proponent of the use of alternating current over direct current. Thus, he came into conflict with Thomas Alva Edison, an advocate of direct current. Westinghouse was convinced that the technology of alternating current was the key to the electrical future. He founded the famous Company named after him and enlisted the services of Nicola Tesla and other inventors in the development of alternating current motors and apparatus for the transmission of high tension current, pioneering in large scale lighting.

GEORGE WESTINGHOUSE (1846 – 1914)

$$
\overline{p} = i_m^2 R < \sin^2 \omega t > \tag{7.5}
$$

Using the trigonometric identity, sin² ω*t* = 1/2 (1– cos 2ω*t*), we have < sin² ωt > = (1/2) (1– < cos 2ω*t >*) and since < cos2ω*t >* = 0******, we have,

$$
< \sin^{2} \omega t > = \frac{1}{2}
$$

Thus,

$$
\overline{p} = \frac{1}{2} i_m^2 R \tag{7.5}
$$

To express ac power in the same form as dc power (*P* = *I*²*R*), a special value of current is defined and used. It is called, *root mean square* (rms) or *effective current* (Fig. 7.3) and is denoted by Iᵣₘₛ or *I*.

![FIGURE 7.3 The rms current I is related to the peak current iₘ by I = iₘ/√2 = 0.707 iₘ.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p235_fig02-d912bc86_13112026.png)

**FIGURE 7.3** The rms current *I* is related to the peak current iₘ by *I =* iₘ/√2 = 0.707 iₘ.

**\*** The average value of a function *F* (*t*) over a period *T* is given by $\langle F(t) \rangle = \dfrac{1}{T} \int_{0}^{T} F(t)\, \mathrm{d}t$

$$
{\color{#00aeef}\text{**}}\;\; < \cos 2\omega t > = \frac{1}{T}\int_{0}^{T} \cos 2\omega t \, dt = \frac{1}{T}\left[\frac{\sin 2\omega t}{2\omega}\right]_{0}^{T} = \frac{1}{2\omega T}\left[\sin 2\omega T - 0\right] = 0
$$

It is defined by

$$
I = \sqrt{\overline{i^2}} = \sqrt{\frac{1}{2} i_m^2} = \frac{i_m}{\sqrt{2}} \\ = 0.707 \; i_m \tag{7.6}
$$

In terms of *I*, the average power, denoted by *P* is

$$
P = \overline{p} = \frac{1}{2} i_m^2 R = I^2 R \tag{7.7}
$$

Similarly, we define the *rms voltage* or *effective voltage* by

$$
V = \frac{v_m}{\sqrt{2}} = 0.707\, v_m \tag{7.8}
$$

From Eq. (7.3), we have

$$
v_m = i_m R \\ \text{or, } \frac{v_m}{\sqrt{2}} = \frac{i_m}{\sqrt{2}} R \\ \text{or, } V = IR \tag{7.9}
$$

Equation (7.9) gives the relation between ac current and ac voltage and is similar to that in the dc case. This shows the advantage of introducing the concept of rms values. In terms of rms values, the equation for power [Eq. (7.7)] and relation between current and voltage in ac circuits are essentially the same as those for the dc case.

It is customary to measure and specify rms values for ac quantities. For example, the household line voltage of 220 V is an rms value with a peak voltage of

$$
v_m = \sqrt{2}\, V = (1.414)(220\ \text{V}) = 311\ \text{V}
$$

In fact, the *I* or rms current is the equivalent dc current that would produce the same average power loss as the alternating current. Equation (7.7) can also be written as

$$
P = V^2 / R = I V \quad (\text{since } V = I R)
$$

**Example 7.1** A light bulb is rated at 100W for a 220 V supply. Find (a) the resistance of the bulb; (b) the peak voltage of the source; and (c) the rms current through the bulb.

**Solution** (a) We are given *P* = 100 W and *V* = 220 V. The resistance of the bulb is

$$
R = \frac{V^{2}}{P} = \frac{(220\,\mathrm{V})^{2}}{100\,\mathrm{W}} = 484\Omega
$$

- (b) The peak voltage of the source is

 **Example 7.1**

$$
v_m = \sqrt{2}V = 311\,\text{V}
$$

- (c) Since, *P* = *I V*

$$
I = \frac{P}{V} = \frac{100\,\text{W}}{220\,\text{V}} = 0.454\text{A}
$$

## 7.3 Representation of AC Current and Voltage by Rotating Vectors — Phasors

In the previous section, we learnt that the current through a resistor is in phase with the ac voltage. But this is not so in the case of an inductor, a capacitor or a combination of these circuit elements. In order to show phase relationship between voltage and current in an ac circuit, we use the notion of *phasors*.

![FIGURE 7.4 (a) A phasor diagram for the circuit in Fig 7.1. (b) Graph of v and i versus ωt.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p237_fig01_13112026.png)

**FIGURE 7.4** (a) A phasor diagram for the circuit in Fig 7.1. (b) Graph of *v* and *i* versus ω*t*.

The analysis of an ac circuit is facilitated by the use of a phasor diagram. A phasor***** is a vector which rotates about the origin with angular speed ω, as shown in Fig. 7.4. The vertical components of phasors **V** and **I** represent the sinusoidally varying quantities *v* and *i*. The magnitudes of phasors **V** and **I** represent the amplitudes or the peak values vₘ and iₘ of these oscillating quantities. Figure 7.4(a) shows the voltage and current phasors and their relationship at time t₁ for the case of an ac source connected to a resistor *i*.e., corresponding to the circuit shown in Fig. 7.1. The projection of voltage and current phasors on vertical axis, i.e., vₘ sinω *t* and iₘ sinω *t*, respectively represent the value of voltage and current at that instant. As they rotate with frequency ω, curves in Fig. 7.4(b) are generated.

From Fig. 7.4(a) we see that phasors **V** and **I** for the case of a resistor are in the same direction. This is so for all times. This means that the phase angle between the voltage and the current is zero.

## 7.4 AC Voltage Applied to an Inductor

Figure 7.5 shows an ac source connected to an inductor. Usually, inductors have appreciable resistance in their windings, but we shall assume that this inductor has negligible resistance. Thus, the circuit is a purely inductive ac circuit. Let the voltage across the source be *v* = vₘ sinω *t*. Using the Kirchhoff’s loop rule, ∑*ε*(t) = 0, and since there is no resistor in the circuit,

![FIGURE 7.5 An ac source connected to an inductor.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p237_fig02_13112026.png)

**FIGURE 7.5** An ac source connected to an inductor.

$$
v - L \frac{\mathrm{d}i}{\mathrm{d}t} = 0 \tag{7.10}
$$

where the second term is the self-induced Faraday emf in the inductor; and *L* is the self-inductance of the inductor. The negative sign follows from Lenz’s law (Chapter 6). Combining Eqs. (7.1) and (7.10), we have

**\*** Though voltage and current in ac circuit are represented by phasors – rotating vectors, they are not vectors themselves. They are scalar quantities. It so happens that the amplitudes and phases of harmonically varying scalars combine mathematically in the same way as do the projections of rotating vectors of corresponding magnitudes and directions. The *rotating vectors* that *represent* harmonically varying scalar quantities are introduced only to provide us with a simple way of adding these quantities using a rule that we already know.

$$
\frac{\mathrm{d}i}{\mathrm{d}t} = \frac{v}{L} = \frac{v_m}{L} \sin \omega t \tag{7.11}
$$

Equation (7.11) implies that the equation for *i*(*t*), the current as a function of time, must be such that its slope d*i*/d*t* is a sinusoidally varying quantity, with the same phase as the source voltage and an amplitude given by vₘ/L. To obtain the current, we integrate d*i*/d*t* with respect to time:

Interactive animation on Phasor diagrams of ac circuits containing, R, L, C and RLC series circuits:

$$
\int \frac{\mathrm{d}i}{\mathrm{d}t}\mathrm{d}t = \frac{v_m}{L}\int \sin(\omega t)\mathrm{d}t
$$

and get,

$$
i = -\frac{v_m}{\omega L} \cos(\omega t) + \text{constant}
$$

The integration constant has the dimension of current and is time-independent. Since the source has an emf which oscillates symmetrically about zero, the current it sustains also oscillates symmetrically about zero, so that no constant or time-independent component of the current exists. Therefore, the integration constant is zero.

http://www.animations.physics.unsw.edu.au//jw/AC.html

Using

$$
-\cos(\omega t) = \sin\left(\omega t - \frac{\pi}{2}\right), \text{ we have}
$$

$$
i = i_m \sin\left(\omega t - \frac{\pi}{2}\right) \tag{7.12}
$$

where $i_m = \dfrac{v_m}{\omega L}$ is the amplitude of the current. The quantity ω *L* is analogous to the resistance and is called *inductive reactance*, denoted by *X<sub>L</sub>*:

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
(b) Graph of v and i versus ωt.](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p239_fig01-cd73a0a2_07122026_f46bf2cc.png)

**FIGURE 7.6** (a) A Phasor diagram for the circuit in Fig. 7.5.
(b) Graph of *v* and *i* versus ω*t*.

We see that the current reaches its maximum value later than the voltage by one-fourth of a period

$$
\left[ \frac{T}{4} = \frac{\pi/2}{\omega} \right]
$$

. You have seen that an inductor has reactance that limits current similar to resistance in a dc circuit. Does it also consume power like a resistance? Let us try to find out.

The instantaneous power supplied to the inductor is

$$
\begin{aligned} p_L = i\,v &= i_m \sin\left(\omega t - \frac{\pi}{2}\right) \times v_m \sin(\omega t) \\ &= -i_m v_m \cos(\omega t) \sin(\omega t) \\ &= -\frac{i_m v_m}{2} \sin(2\omega t) \end{aligned}
$$

So, the average power over a complete cycle is

$$
P_{\mathrm{L}} = \left\langle -\frac{i_m v_m}{2} \sin(2\omega t) \right\rangle \\ = -\frac{i_m v_m}{2} \left\langle \sin(2\omega t) \right\rangle = 0,
$$

since the average of sin (2ω*t*) over a complete cycle is zero.

Thus, the *average power supplied to an inductor over one complete cycle is zero*.

Figure 7.7 explains it in detail.

**Example 7.2** A pure inductor of 25.0 mH is connected to a source of 220 V. Find the inductive reactance and rms current in the circuit if the frequency of the source is 50 Hz. **Solution** The inductive reactance,

$$
X_L = 2 \pi \nu L = 2 \times 3.14 \times 50 \times 25 \times 10^{-3} \, \Omega \\ = 7.85 \Omega
$$

 **Example 7.2**

The rms current in the circuit is

$$
I = \frac{V}{X_L} = \frac{220\,\mathrm{V}}{7.85\,\Omega} = 28\mathrm{A}
$$

![](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p240_fig01_13112026.png)

**0-1** Current *i* through the coil entering at A increase from zero to a maximum value. Flux lines are set up i.e., the core gets magnetised. With the polarity shown voltage and current are both positive. So their product *p* is positive. ENERGY IS ABSORBED FROM THE SOURCE.

![](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p240_fig02_13112026.png)

**1-2** Current in the coil is still positive but is decreasing. The core gets demagnetised and the net flux becomes zero at the end of a half cycle. The voltage *v* is negative (since d*i*/d*t* is negative). The product of voltage and current is negative, and ENERGY IS BEING RETURNED TO SOURCE.

![One complete cycle of voltage/current. Note that the current lags the voltage.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p240_fig03_13112026.png)

*One complete cycle of voltage/current. Note that the current lags the voltage*.

![](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p240_fig04-d9e77b24_13112026.png)

**2-3** Current *i* becomes negative i.e., it enters at B and comes out of A. Since the direction of current has changed, the polarity of the magnet changes. The current and voltage are both negative. So their product *p* is positive. ENERGY IS ABSORBED.

![FIGURE 7.7 Magnetisation and demagnetisation of an inductor.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p240_fig05-b27447f3_13112026.png)

**FIGURE 7.7** Magnetisation and demagnetisation of an inductor.

**3-4** Current *i* decreases and reaches its zero value at 4 when core is demagnetised and flux is zero. The voltage is positive but the current is negative. The power is, therefore, negative. ENERGY ABSORBED DURING THE CYCLE 2-3 IS RETURNED TO THE SOURCE.

## 7.5 AC Voltage Applied to a Capacitor

Figure 7.8 shows an ac source ε generating ac voltage *v* = vₘ sin ωt connected to a capacitor only, a purely capacitive ac circuit.

When a capacitor is connected to a voltage source in a dc circuit, current will flow for the short time required to charge the capacitor. As charge accumulates on the capacitor plates, the voltage across them increases, opposing the current. That is, a capacitor in a dc circuit will limit or oppose the current as it charges. When the capacitor is fully charged, the current in the circuit falls to zero.

![FIGURE 7.8 An ac source connected to a capacitor.](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p241_fig01-7da23a2c_07122026_144351f9.png)

**FIGURE 7.8** An ac source connected to a capacitor.

When the capacitor is connected to an ac source, as in Fig. 7.8, it limits or regulates the current, but does not completely prevent the flow of charge. The capacitor is alternately charged and discharged as the current reverses each half cycle. Let *q* be the charge on the capacitor at any time *t*. The instantaneous voltage *v* across the capacitor is

$$
v = \frac{q}{C} \tag{7.15}
$$

From the Kirchhoff’s loop rule, the voltage across the source and the capacitor are equal,

$$
v_m \sin \omega t = \frac{q}{C}
$$

$$
i = \frac{\mathrm{d}q}{\mathrm{d}t}
$$

To find the current, we use the relation

$$
i = \frac{\mathrm{d}}{\mathrm{d}t}\left(v_m C \sin \omega t\right) = \omega C v_m \cos(\omega t)
$$

Using the relation, $\cos(\omega t) = \sin\left(\omega t + \dfrac{\pi}{2}\right)$, we have

$$
i = i_m \sin\left( \omega t + \frac{\pi}{2} \right) \tag{7.16}
$$

where the amplitude of the oscillating current is iₘ = ωCvₘ. We can rewrite it as

$$
i_m = \frac{v_m}{(1/\omega C)}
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

![FIGURE 7.9 (a) A Phasor diagram for the circuit in Fig. 7.8. (b) Graph of v and i versus ωt.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p242_fig01_13112026.png)

**FIGURE 7.9** (a) A Phasor diagram for the circuit in Fig. 7.8. (b) Graph of *v* and *i* versus ω*t*.

A comparison of Eq. (7.16) with the equation of source voltage, Eq. (7.1) shows that the current is π/2 ahead of voltage. Figure 7.9(a) shows the phasor diagram at an instant *t*₁. Here the current phasor **I** is π/2 ahead of the voltage phasor **V** as they rotate counterclockwise. Figure 7.9(b) shows the variation of voltage and current with time. We see that the current reaches its maximum value earlier than the voltage by one-fourth of a period.

The instantaneous power supplied to the capacitor is

$$
p_c = i\,v = i_m \cos(\omega t) v_m \sin(\omega t) \\ = i_m v_m \cos(\omega t) \sin(\omega t) \\ = \frac{i_m v_m}{2} \sin(2\omega t) \tag{7.19}
$$

So, as in the case of an inductor, the average power

$$
P_C = \left\langle \frac{i_m v_m}{2} \sin(2\omega t) \right\rangle = \frac{i_m v_m}{2} \langle \sin(2\omega t) \rangle = 0
$$

since <sin (2ω*t*)> = 0 over a complete cycle. Figure 7.10 explains it in detail. Thus, we see that in the case of an inductor, the current lags the voltage by π/2 and in the case of a capacitor, the current leads the voltage by π/2.

**Example 7.3** A lamp is connected in series with a capacitor. Predict your observations for dc and ac connections. What happens in each case if the capacitance of the capacitor is reduced? **Solution** When a dc source is connected to a capacitor, the capacitor gets charged and after charging no current flows in the circuit and the lamp will not glow. There will be no change even if *C* is reduced. With ac source, the capacitor offers capacitative reactance (1/ω*C*) and the current flows in the circuit. Consequently, the lamp will shine. Reducing *C* will increase reactance and the lamp will shine less brightly than before.

 **Example 7.3**

**Example 7.4** A 15.0 µF capacitor is connected to a 220 V, 50 Hz source. Find the capacitive reactance and the current (rms and peak) in the circuit. If the frequency is doubled, what happens to the capacitive reactance and the current? **Solution** The capacitive reactance is

 **Example 7.4**

$$
X_C = \frac{1}{2 \pi \nu C} = \frac{1}{2\pi (50 \mathrm{Hz})(15.0 \times 10^{-6} \mathrm{F})} = 212 \, \Omega
$$

The rms current is

![](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p243_fig01_13112026.png)

**0-1** The current *i* flows as shown and from the maximum at 0, reaches a zero value at 1. The plate A is charged to positive polarity while negative charge *q* builds up in B reaching a maximum at 1 until the current becomes zero. The voltage *v*<sub>c</sub> = *q/C* is in phase with *q* and reaches maximum value at *1*. Current and voltage are both positive. So *p* = *v<sub>c</sub>i* is positive. ENERGY IS ABSORBED FROM THE SOURCE DURING THIS QUARTER CYCLE AS THE CAPACITOR IS CHARGED.

![](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p243_fig02_13112026.png)

**1-2** The current *i* reverses its direction. The accumulated charge is depleted i.e., the capacitor is discharged during this quarter cycle. The voltage gets reduced but is still positive. The current is negative. Their product, the power is negative. THE ENERGY ABSORBED DURING THE 1/4 CYCLE **0-1** IS RETURNED DURING THIS QUARTER.

![One complete cycle of voltage/current. Note that the current leads the voltage.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p243_fig03_13112026.png)

One complete cycle of voltage/current. Note that the current leads the voltage.

![](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p243_fig04-48ecd640_13112026.png)

**2-3** As *i* continues to flow from A to B, the capacitor is charged to reversed polarity i.e., the plate B acquires positive and A acquires negative charge. Both the current and the voltage are negative. Their product *p* is positive. The capacitor ABSORBS ENERGY during this 1/4 cycle.

![FIGURE 7.10 Charging and discharging of a capacitor.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p243_fig05-5081115c_13112026.png)

**FIGURE 7.10** Charging and discharging of a capacitor.

**3-4** The current *i* reverses its direction at **3** and flows from B to A. The accumulated charge is depleted and the magnitude of the voltage *v*<sub>c</sub> is reduced. *v*<sub>c</sub> becomes zero at **4** when the capacitor is fully discharged. The power is negative.ENERGY ABSORBED DURING **2-3** IS RETURNED TO THE SOURCE. NET ENERGY ABSORBED IS ZERO.

$$
I = \frac{V}{X_C} = \frac{220\,\mathrm{V}}{212\ \Omega} = 1.04\,\mathrm{A}
$$

The peak current is

$$
i_m = \sqrt{2}I = (1.41)(1.04\ A) = 1.47A
$$

 **Example 7.4**

This current oscillates between +1.47A and –1.47 A, and is ahead of the voltage by π/2. If the frequency is doubled, the capacitive reactance is halved and consequently, the current is doubled.

**Example 7.5** A light bulb and an open coil inductor are connected to an ac source through a key as shown in Fig. 7.11.

![FIGURE 7.11](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p244_fig01-f04c8c52_07122026_088f8592.png)

**FIGURE 7.11**

The switch is closed and after sometime, an iron rod is inserted into the interior of the inductor. The glow of the light bulb (a) increases; (b) decreases; (c) is unchanged, as the iron rod is inserted. Give your answer with reasons.

**Solution** As the iron rod is inserted, the magnetic field inside the coil magnetizes the iron increasing the magnetic field inside it. Hence, the inductance of the coil increases. Consequently, the inductive reactance of the coil increases. As a result, a larger fraction of the applied ac voltage appears across the inductor, leaving less voltage across the bulb. Therefore, the glow of the light bulb decreases.

 **Example 7.5**

## 7.6 AC Voltage Applied to a Series LCR Circuit

Figure 7.12 shows a series LCR circuit connected to an ac source ε. As usual, we take the voltage of the source to be *v = v*ₘ sin ω*t*.

If *q* is the charge on the capacitor and *i* the current, at time *t*, we have, from Kirchhoff’s loop rule:

![FIGURE 7.12 A series LCR circuit connected to an ac source.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p244_fig02_13112026.png)

**FIGURE 7.12** A series *LCR* circuit connected to an ac source.

$$
L \frac{\mathrm{d}i}{\mathrm{d}t} + iR + \frac{q}{C} = v \tag{7.20}
$$

We want to determine the instantaneous current *i* and its phase relationship to the applied alternating voltage *v*. We shall solve this problem by two methods. First, we use the technique of phasors and in the second method, we solve Eq. (7.20) analytically to obtain the time–dependence of *i*.

### 7.6.1 Phasor-diagram solution

From the circuit shown in Fig. 7.12, we see that the resistor, inductor and capacitor are in series. Therefore, the ac current in each element is the same at any time, having the same amplitude and phase. Let it be

$$
i = i_m \sin(\omega t+\phi) \tag{7.21}
$$

where φ is the phase difference between the voltage across the source and the current in the circuit. On the basis of what we have learnt in the previous sections, we shall construct a phasor diagram for the present case.

Let **I** be the phasor representing the current in the circuit as given by Eq. (7.21). Further, let **V<sub>L</sub>**, **V<sub>R</sub>**, **V<sub>C</sub>**, and **V** represent the voltage across the inductor, resistor, capacitor and the source, respectively. From previous section, we know that **V<sub>R</sub>** is parallel to **I, V<sub>C</sub>** is π/2 behind **I** and **V<sub>L</sub>** is π/2 ahead of **I. V<sub>L</sub>**, **V<sub>R</sub>**, **V<sub>C</sub>** and **I** are shown in Fig. 7.13(a) with apppropriate phase-relations.

![FIGURE 7.13 (a) Relation between the phasors VL, VR, VC, and I, (b) Relation between the phasors VL, VR, and (VL + VC) for the circuit in Fig. 7.12.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p245_fig01_13112026.png)

**FIGURE 7.13** (a) Relation between the phasors **V**<sub>L</sub>, **V**<sub>R</sub>, **V**<sub>C</sub>, and *I*, (b) Relation between the phasors **V**<sub>L</sub>, **V**<sub>R</sub>, and (**V**<sub>L</sub> + **V**<sub>C</sub>) for the circuit in Fig. 7.12.

The length of these phasors or the amplitude of **V<sub>R</sub>**, **V<sub>C</sub>** and **V<sub>L</sub>** are:

$$
v_{Rm} = i_m R, \; v_{Cm} = i_m X_C, \; v_{Lm} = i_m X_L \tag{7.22}
$$

The voltage Equation (7.20) for the circuit can be written as

$$
v_L + v_R + v_C = v \tag{7.23}
$$

The phasor relation whose vertical component gives the above equation is

$$
\mathbf{V}_{\mathbf{L}} + \mathbf{V}_{\mathbf{R}} + \mathbf{V}_{\mathbf{C}} = \mathbf{V} \tag{7.24}
$$

This relation is represented in Fig. 7.13(b). Since **Vc** and **V<sub>L</sub>** are always along the same line and in opposite directions, they can be combined into a single phasor (**V<sub>C</sub>** + **V<sub>L</sub>**) which has a magnitude |vCm – v*<sub>Lm</sub>*|. Since **V** is represented as the hypotenuse of a right-triangle whose sides are **V<sub>R</sub>** and (**V<sub>C</sub>** + **V<sub>L</sub>**), the pythagorean theorem gives:

$$
v_m^2 = v_{Rm}^2 + \left(v_{Cm} - v_{Lm}\right)^2
$$

Substituting the values of *v<sub>Rm</sub>*, *v<sub>Cm</sub>*, and *v<sub>Lm</sub>* from Eq. (7.22) into the above equation, we have

$$
v_m^2 = (i_m R)^2 + (i_m X_C - i_m X_L)^2 \\ = i_m^2 \left[ R^2 + (X_C - X_L)^2 \right]
$$

$$
\text{or,}\qquad i_m = \frac{v_m}{\sqrt{R^2 + (X_C - X_L)^2}} \tag{7.25}
$$

By analogy to the resistance in a circuit, we introduce the *impedance Z* in an ac circuit:

$$
i_m = \frac{v_m}{Z} \tag{7.25}
$$

$$
\text{where } Z = \sqrt{R^2 + (X_C - X_L)^2} \tag{7.26}
$$

Since phasor **I** is always parallel to phasor **V<sub>R</sub>**, the phase angle φ is the angle between **V<sub>R</sub>** and **V** and can be determined from Fig. 7.14:

![FIGURE 7.14 Impedance diagram.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p246_fig01_13112026.png)

**FIGURE 7.14** Impedance diagram.

$$
\tan \phi = \frac{v_{Cm} - v_{Lm}}{v_{Rm}}
$$

Using Eq. (7.22), we have

$$
\tan \phi = \frac{X_C - X_L}{R} \tag{7.27}
$$

Equations (7.26) and (7.27) are graphically shown in Fig. (7.14). This is called *Impedance diagram* which is a right-triangle with *Z* as its hypotenuse.

Equation 7.25(a) gives the amplitude of the current and Eq. (7.27) gives the phase angle. With these, Eq. (7.21) is completely specified.

If *X<sub>C</sub>* > *X<sub>L</sub>*, φ is positive and the circuit is predominantly capacitive. Consequently, the current in the circuit leads the source voltage. If *Xc* < *X<sub>L</sub>*, φ is negative and the circuit is predominantly inductive. Consequently, the current in the circuit lags the source voltage.

Figure 7.15 shows the phasor diagram and variation of *v* and *i* with ω *t* for the case *X<sub>C</sub>* > *X<sub>L</sub>*.

Thus, we have obtained the amplitude and phase of current for an *LCR* series circuit using the technique of phasors. But this method of analysing ac circuits suffers from certain disadvantages. First, the phasor diagram say nothing about the initial condition. One can take any arbitrary value of *t* (say, *t*₁, as done throughout this chapter) and draw different phasors which show the relative angle between different phasors. The solution so obtained is called the *steady-state solution*. This is not a general solution. Additionally, we do have a *transient solution* which exists even for *v* = 0. The general solution is the sum of the transient solution and the steady-state solution. After a sufficiently long time, the effects of the transient solution die out and the behaviour of the circuit is described by the steady-state solution.

![FIGURE 7.15 (a) Phasor diagram of V and I.
(b) Graphs of v and i versus ω t for a series LCR circuit where XC > XL.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p246_fig02_13112026.png)

**FIGURE 7.15** (a) Phasor diagram of **V** and **I**.
(b) Graphs of *v* and *i* versus ω *t* for a series *LCR* circuit where *X<sub>C</sub>* > *X<sub>L</sub>*.

### 7.6.2 Analytical solution

The voltage equation for the circuit is

$$
L \frac{\mathrm{d}i}{\mathrm{d}t} + Ri + \frac{q}{C} = v \\ = v_m \sin \omega t
$$

We know that *i* = d*q*/d*t*. Therefore, d*i*/d*t* = d²*q*/d*t*². Thus, in terms of *q*, the voltage equation becomes

$$
L \frac{\mathrm{d}^2 q}{\mathrm{d}t^2} + R \frac{\mathrm{d}q}{\mathrm{d}t} + \frac{q}{C} = v_m \sin \omega t \tag{7.28}
$$

This is like the equation for a forced, damped oscillator, [see Eq. {14.37(b)} in Class XI Physics Textbook]. Let us assume a solution

$$
q = q_m \sin (\omega t + \theta) \quad [7.29(a)] \\ \text{so that } \frac{\mathrm{d}q}{\mathrm{d}t} = q_m \omega \cos(\omega t + \theta) \quad [7.29(b)] \\ \text{and } \frac{\mathrm{d}^2 q}{\mathrm{d}t^2} = -q_m \omega^2 \sin(\omega t + \theta) \quad [7.29(c)]
$$
[7.29(a)], [7.29(b)], [7.29(c)]

Substituting these values in Eq. (7.28), we get

$$
q_m \omega \left[ R \cos(\omega t + \theta) + (X_C - X_L) \sin(\omega t + \theta) \right] = v_m \sin \omega t \tag{7.30}
$$

where we have used the relation *X<sub>c</sub>*= 1/ω*C, X<sub>L</sub>* = ω *L*. Multiplying and dividing Eq. (7.30) by , we have

$$
Z = \sqrt{R^2 + \left(X_c - X_L\right)^2}
$$

$$
q_m \omega Z \left[ \frac{R}{Z} \cos(\omega t + \theta) + \frac{(X_C - X_L)}{Z} \sin(\omega t + \theta) \right] = v_m \sin \omega t \tag{7.31}
$$

$$
\text{Now, let } \frac{R}{Z} = \cos \phi \\ \text{and } \frac{(X_C - X_L)}{Z} = \sin \phi \\ \text{so that } \phi = \tan^{-1} \frac{X_C - X_L}{R} \tag{7.32}
$$

Substituting this in Eq. (7.31) and simplifying, we get:

$$
q_m \omega Z \cos(\omega t + \theta - \phi) = v_m \sin \omega t \tag{7.33}
$$

Comparing the two sides of this equation, we see that

$$
v_m = q_m \omega Z = i_m Z
$$

where

$$
i_m = q_m \omega \\ \text{and } \theta - \phi = -\frac{\pi}{2} \text{ or } \theta = -\frac{\pi}{2} + \phi
$$
[7.33(a)], [7.33(b)]

Therefore, the current in the circuit is

$$
i = \frac{\mathrm{d}q}{\mathrm{d}t} = q_m \omega \cos(\omega t + \theta) \\ = i_m cos(\omega t + \theta) \\ \text{or} \quad i = i_m \sin(\omega t + \phi) \qquad (7.34) \\ \text{where } i_m = \frac{v_m}{Z} = \frac{v_m}{\sqrt{R^2 + (X_C - X_L)^2}} \qquad [7.34(a)] \\ \text{and } \phi = \tan^{-1} \frac{X_C - X_L}{R}
$$
(7.34); [7.34(a)]

Thus, the analytical solution for the amplitude and phase of the current in the circuit agrees with that obtained by the technique of phasors.

### 7.6.3 Resonance

An interesting characteristic of the series *RLC* circuit is the phenomenon of resonance. The phenomenon of resonance is common among systems that have a tendency to oscillate at a particular frequency. This frequency is called the system’s *natural frequency*. If such a system is driven by an energy source at a frequency that is near the natural frequency, the amplitude of oscillation is found to be large. A familiar example of this phenomenon is a child on a swing. The swing has a natural frequency for swinging back and forth like a pendulum. If the child pulls on the rope at regular intervals and the frequency of the pulls is almost the same as the frequency of swinging, the amplitude of the swinging will be large (Chapter 14, Class XI).

For an *RLC* circuit driven with voltage of amplitude vₘ and frequency ω, we found that the current amplitude is given by

$$
i_m = \frac{v_m}{Z} = \frac{v_m}{\sqrt{R^2 + (X_C - X_L)^2}}
$$

with *X<sub>c</sub>* = 1/ω*C* and *X<sub>L</sub>* = ω*L*. So if ω is varied, then at a particular frequency ω₀, X*<sub>c</sub>* = *X<sub>L</sub>*, and the impedance is minimum

$$
\left(Z = \sqrt{R^2 + 0^2} = R\right)
$$

. This frequency is called the *resonant frequency*:

$$
X_c = X_L \text{ or } \frac{1}{\omega_0 C} = \omega_0 L \\ \text{or} \quad \omega_0 = \frac{1}{\sqrt{LC}} \tag{7.35}
$$

At resonant frequency, the current amplitude is maximum; iₘ = vₘ/R.

Figure 7.16 shows the variation of iₘ with ω in a RLC series circuit with L = 1.00 mH, C = 1.00 nF for two values of R: (*i*) *R* = 100 Ω and (ii) *R* = 200 Ω. For the source applied vₘ = 100 V. ω₀ for this case is 1/√LC = 1.00×10⁶ rad/s.

![FIGURE 7.16 Variation of iₘ with ω for two cases: (i) R = 100 Ω, (ii) R = 200 Ω, L = 1.00 mH.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p248_fig01_13112026.png)

**FIGURE 7.16** Variation of iₘ with ω for two cases: (i) *R =* 100 Ω, (ii) *R =* 200 Ω, *L =* 1.00 mH.

We see that the current amplitude is maximum at the resonant frequency. Since iₘ = vₘ / R at resonance, the current amplitude for case (*i*) is twice to that for case (ii).

Resonant circuits have a variety of applications, for example, in the tuning mechanism of a radio or a TV set. The antenna of a radio accepts signals from many broadcasting stations. The signals picked up in the antenna acts as a source in the tuning circuit of the radio, so the circuit can be driven at many frequencies.

But to hear one particular radio station, we tune the radio. In tuning, we vary the capacitance of a capacitor in the tuning circuit such that the resonant frequency of the circuit becomes nearly equal to the frequency of the radio signal received. When this happens, the amplitude of the current with the frequency of the signal of the particular radio station in the circuit is maximum.

*It is important to note that resonance phenomenon is exhibited by a circuit only if both L and C are present in the circuit. Only then do the voltages across L and C cancel each other (both being out of phase) and the current amplitude is v*ₘ*/R, the total source voltage appearing across R. This means that we cannot have resonance in a RL or RC circuit*.

#### Sharpness of resonance

The amplitude of the current in the series *LCR* circuit is given by

$$
i_m = \frac{v_m}{\sqrt{R^2 + \left(\omega L - \frac{1}{\omega C}\right)^2}}
$$

and is maximum when ω = ω₀ = 1/√LC. The maximum value is iₘᵐᵃˣ = vₘ/*R*.

For values of ω other than ω₀, the amplitude of the current is less than the maximum value. Suppose we choose a value of ω for which the current amplitude is 1/√2 times its maximum value. At this value, the power dissipated by the circuit becomes half. From the curve in Fig. (7.16), we see that there are two such values of ω, say, ω₁ and ω₂, one greater and the other smaller than ω₀ and symmetrical about ω₀. We may write

$$
\omega_1 = \omega_0 + \Delta\omega \\ \omega_2 = \omega_0 - \Delta\omega
$$

The difference ω₁ – ω₂ = 2∆ω is often called the *bandwidth* of the circuit. The quantity (ω₀ / 2∆ω) is regarded as a measure of the sharpness of resonance. The smaller the ∆ω, the sharper or narrower is the resonance. To get an expression for ∆ω, we note that the current amplitude iₘ is

(1/√2)iₘᵐᵃˣ for ω₁ = ω₀ + ∆ω. Therefore,

$$
\text{at } \omega_1, \quad i_m = \frac{v_m}{\sqrt{R^2 + \left(\omega_1 L - \frac{1}{\omega_1 C}\right)^2}} = \frac{i_m^{\max}}{\sqrt{2}} = \frac{v_m}{R\sqrt{2}}
$$

$$
\text{or} \quad \sqrt{R^{2} + \left( \omega_{1} L - \frac{1}{\omega_{1} C} \right)^{2}} = R\sqrt{2}
$$

$$
\text{or}\qquad R^2 + \left( \omega_1 L - \frac{1}{\omega_1 C} \right)^2 = 2R^2
$$

$$
\omega_1 L - \frac{1}{\omega_1 C} = R
$$

which may be written as,

$$
(\omega_0 + \Delta\omega) L - \frac{1}{(\omega_0 + \Delta\omega) C} = R
$$

$$
\omega_0 L \left(1 + \frac{\Delta\omega}{\omega_0}\right) - \frac{1}{\omega_0 C \left(1 + \frac{\Delta\omega}{\omega_0}\right)} = R
$$

Using ω₀² = 1/(LC) in the second term on the left hand side, we get

$$
\omega_0 L\left(1+\frac{\Delta\omega}{\omega_0}\right)-\frac{\omega_0 L}{\left(1+\frac{\Delta\omega}{\omega_0}\right)}=R
$$

We can approximate (1 + Δω/ω₀)⁻¹ as (1 <sup>−</sup> Δω/*ω*₀) since Δω/ω₀ <<<sup>1</sup>. Therefore,

$$
\omega_0 L\left(1+\frac{\Delta\omega}{\omega_0}\right)-\omega_0 L\left(1-\frac{\Delta\omega}{\omega_0}\right)=R
$$

$$
\text{or} \quad \omega_0 L \frac{2\Delta\omega}{\omega_0} = R
$$

$$
\Delta \omega = \frac{R}{2L} \tag{7.36}
$$

The sharpness of resonance is given by,

$$
\frac{\omega_0}{2\Delta\omega} = \frac{\omega_0 L}{R} \tag{7.36}
$$

The ratio ω₀L/R is also called the *quality factor, Q* of the circuit.

$$
Q = \frac{\omega_0 L}{R} \tag{7.36}
$$

From Eqs. [7.36 (b)] and [7.36 (c)], we see that 2Δω = ω₀/*Q*. So, larger the value of *Q*, the smaller is the value of 2∆ω or the bandwidth and sharper is the resonance. Using ω₀² = 1/LC, Eq. [7.36(c)] can be equivalently expressed as *Q* = 1/ω₀*CR*.

We see from Fig. 7.15, that if the resonance is less sharp, not only is the maximum current less, the circuit is close to resonance for a larger range ∆ω of frequencies and the tuning of the circuit will not be good. So, less sharp the resonance, less is the selectivity of the circuit or vice versa. From Eq. (7.36), we see that if quality factor is large, i.e., *R* is low or *L* is large, the circuit is more selective.

**Example 7.6** A resistor of 200 Ω and a capacitor of 15.0 µF are connected in series to a 220 V, 50 Hz ac source. (a) Calculate the current in the circuit; (b) Calculate the voltage (rms) across the resistor and the capacitor. Is the algebraic sum of these voltages more than the source voltage? If yes, resolve the paradox.

**Solution** Given

$$
R = 200\,\Omega,\ C = 15.0\,\mu\mathrm{F} = 15.0 \times 10^{-6}\,\mathrm{F} \\ V = 220\,\mathrm{V},\ \nu = 50\,\mathrm{Hz}
$$

(a) In order to calculate the current, we need the impedance of the circuit. It is

$$
\begin{aligned} Z &= \sqrt{R^2 + X_C^2} = \sqrt{R^2 + (2\pi \nu C)^{-2}} \\ &= \sqrt{(200\,\Omega)^2 + (2 \times 3.14 \times 50 \times 15.0 \times 10^{-6}\,\mathrm{F})^{-2}} \\ &= \sqrt{(200\,\Omega)^2 + (212.3\,\Omega)^2} \\ &= 291.67\,\Omega \end{aligned}
$$

Therefore, the current in the circuit is

$$
I = \frac{V}{Z} = \frac{220\,\mathrm{V}}{291.5\,\Omega} = 0.755\,\mathrm{A}
$$

- (b) Since the current is the same throughout the circuit, we have

$$
V_R = I\,R = (0.755\,\mathrm{A})(200\,\Omega) = 151\,\mathrm{V} \\ V_C = I\,X_C = (0.755\,\mathrm{A})(212.3\,\Omega) = 160.3\,\mathrm{V}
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
i_m = \frac{v_m}{Z} \text{ and } \phi = \tan^{-1}\left(\frac{X_C - X_L}{R}\right)
$$

Therefore, the instantaneous power *p* supplied by the source is

$$
p = v i = \left( v_m \sin \omega t \right) \times \left[ i_m \sin(\omega t + \phi) \right] \\ = \frac{v_m i_m}{2} \left[ \cos \phi - \cos(2\omega t + \phi) \right] \tag{7.37}
$$

The average power over a cycle is given by the average of the two terms in R.H.S. of Eq. (7.37). It is only the second term which is time-dependent. Its average is zero (the positive half of the cosine cancels the negative half). Therefore,

$$
P = \frac{v_m i_m}{2} \cos \phi = \frac{v_m}{\sqrt{2}} \frac{i_m}{\sqrt{2}} \cos \phi \\ = V\, I \cos \phi \tag{7.38}
$$

This can also be written as,

$$
P = I^2 Z \cos \phi \tag{7.38}
$$

So, the average power dissipated depends not only on the voltage and current but also on the cosine of the phase angle φ between them. The quantity cosφ is called the *power factor*. Let us discuss the following cases:

**Case (i)** *Resistive circuit*: If the circuit contains only pure *R*, it is called *resistive*. In that case φ = 0, cos φ = 1. There is maximum power dissipation.

**Case (ii)** *Purely inductive or capacitive circuit*: If the circuit contains only an inductor or capacitor, we know that the phase difference between voltage and current is π/2. Therefore, cos φ = 0, and no power is dissipated even though a current is flowing in the circuit. This current is sometimes referred to as *wattless current*.

**Case (iii)** *LCR series circuit*: In an *LCR* series circuit, power dissipated is given by Eq. (7.38) where φ = tan⁻¹ (*X<sub>c</sub>* – *X<sub>L</sub>* )/ *R*. So, φ may be non-zero in a *RL* or *RC* or *RCL* circuit. Even in such cases, power is dissipated only in the resistor.

**Case (iv)** *Power dissipated at resonance in LCR circuit*: At resonance *X<sub>c</sub>* – *X<sub>L</sub>*= 0, and φ = 0. Therefore, cosφ = 1 and *P = I*²*Z* = *I*² *R*. That is, maximum power is dissipated in a circuit (through *R*) at resonance.

 **Example 7.7**

**Example 7.7** (a) For circuits used for transporting electric power, a low power factor implies large power loss in transmission. Explain. (b) Power factor can often be improved by the use of a capacitor of appropriate capacitance in the circuit. Explain.

**Solution** (a) We know that *P* = *I V* cosφ where cosφ is the power factor. To supply a given power at a given voltage, if cosφ is small, we have to increase current accordingly. But this will lead to large power loss (*I*²*R*) in transmission.

(b)Suppose in a circuit, current *I* lags the voltage by an angle φ. Then power factor cosφ =*R/Z*.

We can improve the power factor (tending to 1) by making *Z* tend to *R*. Let us understand, with the help of a phasor diagram (Fig. 7.17) how this can be achieved. Let us resolve **I** into two components. **I***<sub>p</sub>* along the applied voltage **V** and **I***<sub>q</sub>* perpendicular to the applied voltage. **I***<sub>q</sub>* as you have learnt in Section 7.7, is called the wattless component since corresponding to this component of current, there is no power loss. **I**<sub>P</sub> is known as the power component because it is in phase with the voltage and corresponds to power loss in the circuit.

![FIGURE 7.17](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p253_fig01_13112026.png)

**FIGURE 7.17**

 **Example 7.7**

It’s clear from this analysis that if we want to improve power factor, we must completely neutralize the lagging wattless current **I**<sub>q</sub> by an equal leading wattless current **I**′<sub>q</sub>. This can be done by connecting a capacitor of appropriate value in parallel so that **I**<sub>q</sub> and **I**′<sub>q</sub> cancel each other and *P* is effectively *I*<sub>p</sub> *V*.

**Example 7.8** A sinusoidal voltage of peak value 283 V and frequency 50 Hz is applied to a series *LCR* circuit in which R = 3 Ω, *L* = 25.48 mH, and C = 796 µF. Find (a) the impedance of the circuit; (b) the phase difference between the voltage across the source and the current; (c) the power dissipated in the circuit; and (d) the power factor.

**Solution** (a) To find the impedance of the circuit, we first calculate *X*<sub>L</sub> and *X*<sub>C</sub>.

 **Example 7.8**

$$
X_L = 2\pi\nu L \\ = 2 \times 3.14 \times 50 \times 25.48 \times 10^{-3}\ \Omega = 8\ \Omega \\ X_C = \frac{1}{2\pi\nu C}
$$

$$
= \frac{1}{2 \times 3.14 \times 50 \times 796 \times 10^{-6}} = 4 \Omega
$$

Therefore,

$$
Z = \sqrt{R^2 + (X_L - X_C)^2} = \sqrt{3^2 + (8-4)^2} \\ = 5\ \Omega
$$

$$
\text{(b) Phase difference, } \phi = \tan^{-1} \frac{X_C - X_L}{R} \\ = \tan^{-1} \left( \frac{4 - 8}{3} \right) = -53.1^{\circ}
$$

Since φ is negative, the current in the circuit lags the voltage across the source.

(c) The power dissipated in the circuit is

$$
P = I^{2}R
$$

 **Example 7.8**

$$
I = \frac{i_m}{\sqrt{2}} = \frac{1}{\sqrt{2}}\left(\frac{283}{5}\right) = 40\mathrm{A}
$$

Therefore, *P* = (40A)² × 3 Ω = 4800 W

(d) Power factor = cos φ = cos(–53.1°) = 0.6

**Example 7.9** Suppose the frequency of the source in the previous example can be varied. (a) What is the frequency of the source at which resonance occurs? (b) Calculate the impedance, the current, and the power dissipated at the resonant condition.

**Solution**

(a) The frequency at which the resonance occurs is

$$
\omega_0 = \frac{1}{\sqrt{LC}} = \frac{1}{\sqrt{25.48 \times 10^{-3} \times 796 \times 10^{-6}}} \\ = 222.1 \text{rad/s}
$$

$$
\nu_r = \frac{\omega_0}{2\pi} = \frac{221.1}{2 \times 3.14} \text{Hz} = 35.4 \text{Hz}
$$

(b) The impedance *Z* at resonant condition is equal to the resistance:

$$
Z = R = 3 \Omega
$$

The rms current at resonance is

$$
= \frac{V}{Z} = \frac{V}{R} = \left( \frac{283}{\sqrt{2}} \right) \frac{1}{3} = 66.7 \mathrm{A}
$$

The power dissipated at resonance is

 **Example 7.9**

$$
P = I^{2} \times R = (66.7)^{2} \times 3 = 13.35 \text{ kW}
$$

You can see that in the present case, power dissipated at resonance is more than the power dissipated in Example 7.8.

**Example 7.10** At an airport, a person is made to walk through the doorway of a metal detector, for security reasons. If she/he is carrying anything made of metal, the metal detector emits a sound. On what principle does this detector work? **Solution** The metal detector works on the principle of resonance in ac circuits. When you walk through a metal detector, you are, in fact, walking through a coil of many turns. The coil is connected to a capacitor tuned so that the circuit is in resonance. When you walk through with metal in your pocket, the impedance of the circuit changes – resulting in significant change in current in the circuit. This change in current is detected and the electronic circuitry causes a sound to be emitted as an alarm.

 **Example 7.10**

## 7.8 LC Oscillations

We know that a capacitor and an inductor can store electrical and magnetic energy, respectively. When a capacitor (initially charged) is connected to an inductor, the charge on the capacitor and the current in the circuit exhibit the phenomenon of electrical oscillations similar to oscillations in mechanical systems (Chapter 14, Class XI).

![FIGURE 7.18 At the instant shown, the current is increasing; so the polarity of induced emf in the inductor is as shown.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p255_fig01_13112026.png)

**FIGURE 7.18** At the instant shown, the current is increasing; so the polarity of induced emf in the inductor is as shown.

Let a capacitor be charged qₘ (at *t* = 0) and connected to an inductor as shown in Fig. 7.18.

The moment the circuit is completed, the charge on the capacitor starts decreasing, giving rise to current in the circuit. Let *q* and *i* be the charge and current in the circuit at time *t*. Since d*i*/d*t* is positive, the induced emf in *L* will have polarity as shown, i.e., *v<sub>b</sub>* < *v<sub>a</sub>*. According to Kirchhoff’s loop rule,

$$
\frac{q}{C} - L\frac{\mathrm{d}i}{\mathrm{d}t} = 0 \tag{7.39}
$$

*i* = – (d*q*/d*t*) in the present case (as *q* decreases, *i* increases). Therefore, Eq. (7.39) becomes:

$$
\frac{\mathrm{d}^2 q}{\mathrm{d}t^2} + \frac{1}{LC} q = 0 \tag{7.40}
$$

This equation has the form d²x/dt² + ω₀²x = 0 for a simple harmonic oscillator. The charge on the capacitor, therefore, oscillates with a natural frequency

$$
\omega_0 = \frac{1}{\sqrt{LC}} \tag{7.41}
$$

and varies sinusoidally with time as

$$
q = q_m \cos\left(\omega_0 t + \phi\right) \tag{7.42}
$$

where qₘ is the maximum value of *q* and φ is a phase constant. Since *q* = qₘ at *t* = 0, we have cos φ =1 or φ = 0. Therefore, in the present case,

$$
q = q_m \cos(\omega_0 t) \tag{7.43}
$$

The current i (= −dq/d*t*) is given by

$$
i = i_m \sin(\omega_0 t) \tag{7.44}
$$

where iₘ = ω₀qₘ

Let us now try to visualise how this oscillation takes place in the circuit.

Figure 7.19(a) shows a capacitor with initial charge qₘ connected to an ideal inductor. The electrical energy stored in the charged capacitor is . Since, there is no current in the circuit, energy in the inductor is zero. Thus, the total energy of *LC* circuit is,

$$
U = U_E = \frac{1}{2} \frac{q_m^2}{C}
$$

![FIGURE 7.19 The oscillations in an LC circuit are analogous to the oscillation of a block at the end of a spring. The figure depicts one-half of a cycle.](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p256_fig01_13112026.png)

**FIGURE 7.19** The oscillations in an *LC* circuit are analogous to the oscillation of a block at the end of a spring. The figure depicts one-half of a cycle.

At *t* = 0, the switch is closed and the capacitor starts to discharge [Fig. 7.19(b)]. As the current increases, it sets up a magnetic field in the inductor and thereby, some energy gets stored in the inductor in the form of magnetic energy: *U<sub>B</sub>* = (1/2) *Li*². As the current reaches its maximum value iₘ, (at *t* = *T*/4) as in Fig. 7.19(c), all the energy is stored in the magnetic field: *U<sub>B</sub>* = (1/2) *Li*ₘ². You can easily check that the maximum electrical energy equals the maximum magnetic energy. The capacitor now has no charge and hence no energy. The current now starts charging the capacitor, as in Fig. 7.19(d). This process continues till the capacitor is fully charged (at *t* = *T*/2) [Fig. 7.19(e)]. But it is charged with a polarity opposite to its initial state in Fig. 7.19(a). The whole process just described will now repeat itself till the system reverts to its original state. Thus, the energy in the system oscillates between the capacitor and the inductor.

The *LC* oscillation is similar to the mechanical oscillation of a block attached to a spring. The lower part of each figure in Fig. 7.19 depicts the corresponding stage of a mechanical system (a block attached to a spring). As noted earlier, for a block of a mass *m* oscillating with frequency ω₀, the equation is

$$
\frac{d^{2}x}{dt^{2}} + \omega_{0}^{2} x = 0
$$

Here, ω₀ = √(k/m) , and k is the spring constant. So, *x* corresponds to q. In case of a mechanical system F = ma = m (dv/dt) = m (d²x/dt²). For an electrical system, ε = –L (di/dt) = –L (d²q/dt²). Comparing these two equations, we see that L is analogous to mass m: L is a measure of resistance to change in current. In case of LC circuit, ω₀ = 1/√LC and for mass on a spring, ω₀ = √(*k*/m) . So, 1/C is analogous to *k*. The constant k (=F/*x*) tells us the (external) force required to produce a unit displacement whereas 1/C (=V/*q*) tells us the potential difference required to store a unit charge. Table 7.1 gives the analogy between mechanical and electrical quantities.

**Table 7.1 Analogies between mechanical and ELECTRICAL QUANTITIES**

| Mechanical system | Electrical system |
| --- | --- |
| Mass m | Inductance L |
| Force constant k | Reciprocal capacitance 1/C |
| Displacement x | Charge q |
| Velocity v = dx/dt | Current i = dq/dt |
| Mechanical energy | Electromagnetic energy |
| E = \frac{1}{2}kx<sup>2</sup> + \frac{1}{2}mv<sup>2</sup> | U = \frac{1}{2}\frac{q<sup>2</sup>}{C} + \frac{1}{2}Li<sup>2</sup> |

*Note that the above discussion of LC oscillations is not realistic for two reasons*:

- (i) Every inductor has some resistance. The effect of this resistance is to introduce a damping effect on the charge and current in the circuit and the oscillations finally die away.
- (ii) Even if the resistance were zero, the total energy of the system would not remain constant. It is radiated away from the system in the form of electromagnetic waves (discussed in the next chapter). In fact, radio and TV transmitters depend on this radiation.

### Two different phenomena, same mathematical treatment

You may like to compare the treatment of a forced damped oscillator discussed in Section 14.10 of Class XI physics textbook, with that of an *LCR* circuit when an ac voltage is applied in it. We have already remarked that Eq. [14.37(b)] of Class XI Textbook is exactly similar to Eq. (7.28) here, although they use different symbols and parameters. Let us therefore list the equivalence between different quantities in the two situations:

| Forced oscillations | Driven LCR circuit |
| --- | --- |
| $m \frac{d^2x}{dt^2} + b \frac{dx}{dt} + kx = F \cos \omega_d \, t$ | $L \frac{\mathrm{d}^2q}{\mathrm{d}t^2} + R \frac{\mathrm{d}q}{\mathrm{d}t} + \frac{q}{C} = v_m \sin \omega t$ |
| Displacement, $x$ | Charge on capacitor, $q$ |
| Time, $t$ | Time, $t$ |
| Mass, $m$ | Self inductance, $L$ |
| Damping constant, $b$ | Resistance, $R$ |
| Spring constant, $k$ | Inverse capacitance, $1/C$ |
| Driving frequency, $\omega_\mathrm{d}$ | Driving frequency, $\omega$ |
| Natural frequency of oscillations, $\omega$ | Natural frequency of LCR circuit, $\omega_0$ |
| Amplitude of forced oscillations, $A$ | Maximum charge stored, $q_m$ |
| Amplitude of driving force, $F_0$ | Amplitude of applied voltage, $v_m$ |

Natural frequency of oscillations, ω Natural frequency of LCR circuit, ω<sub>0</sub> Amplitude of forced oscillations, *A* Maximum charge stored, *q<sub>m</sub>* Amplitude of driving force, *F*<sub>0</sub> Amplitude of applied voltage, *v<sub>m</sub>*

You must note that since *x* corresponds to *q*, the amplitude *A* (maximum displacement) will correspond to the maximum charge stored, *q*ₘ. Equation [14.39 (a)] of Class XI gives the amplitude of oscillations in terms of other parameters, which we reproduce here for convenience:

$$
A = \frac{F_0}{\left\{m^2(\omega^2 - \omega_d^2)^2 + \omega_d^2 b^2\right\}^{1/2}}
$$

Replace each parameter in the above equation by the corresponding electrical quantity, and see what happens. Eliminate *L, C*, ω, and ω₀, using X*<sup>L</sup>*= ω*L, X<sup>C</sup>* = 1/ω*C*, and ω₀² = 1/*LC*. When you use Eqs. (7.33) and (7.34), you will see that there is a perfect match.

You will come across numerous such situations in physics where diverse physical phenomena are represented by the same mathematical equation. If you have dealt with one of them, and you come across another situation, you may simply replace the corresponding quantities and interpret the result in the new context. We suggest that you may try to find more such parallel situations from different areas of physics. One must, of course, be aware of the differences too.

**Example 7.11** Show that in the free oscillations of an *LC* circuit, the sum of energies stored in the capacitor and the inductor is constant in time. **Solution** Let *q*₀ be the initial charge on a capacitor. Let the charged capacitor be connected to an inductor of inductance *L*. As you have studied in Section 7.8, this LC circuit will sustain an oscillation with frquency

$$
\omega \left( = 2 \pi \nu = \frac{1}{\sqrt{LC}} \right)
$$

At an instant *t*, charge *q* on the capacitor and the current *i* are given by: *q* (*t*) = *q*₀ cos ω t i (*t*) = – *q*₀ ω sin ω *t* Energy stored in the capacitor at time *t* is

$$
U_E = \frac{1}{2} C \ V^2 = \frac{1}{2} \frac{q^2}{C} = \frac{q_0^2}{2C} \cos^2 (\omega t)
$$

Energy stored in the inductor at time *t* is

$$
U_M = \frac{1}{2} L i^2 \\ = \frac{1}{2} L q_0^2 \omega^2 \sin^2(\omega t) \\ = \frac{q_0^2}{2C} \sin^2(\omega t) \quad \left(\because \omega = 1/\sqrt{LC}\right)
$$

Sum of energies

$$
U_E + U_M = \frac{q_0^2}{2C}\left(\cos^2 \omega t + \sin^2 \omega t\right) \\ = \frac{q_0^2}{2C}
$$

 **Example 7.11**

This sum is constant in time as qₒ and *C*, both are time-independent. Note that it is equal to the initial energy of the capacitor. Why it is so? Think!

## 7.9 Transformers

For many purposes, it is necessary to change (or transform) an alternating voltage from one to another of greater or smaller value. This is done with a device called *transformer* using the principle of mutual induction.

A transformer consists of two sets of coils, insulated from each other. They are wound on a soft-iron core, either one on top of the other as in Fig. 7.20(a) or on separate limbs of the core as in Fig. 7.20(b). One of the coils called the *primary coil* has Nₚ turns. The other coil is called the *secondary coil*; it has Nₛ turns. Often the primary coil is the input coil and the secondary coil is the output coil of the transformer.

![FIGURE 7.20 Two arrangements for winding of primary and secondary coil in a transformer: (a) two coils on top of each other, (b) two coils on separate limbs of the core.](https://d30lmobgrc5gb8.cloudfront.net/general/07122026/ncert/2022-23/PHY12O/ch07/p260_fig01-afe25a78_07122026_f37fb053.png)

**FIGURE 7.20** Two arrangements for winding of primary and secondary coil in a transformer: (a) two coils on top of each other, (b) two coils on separate limbs of the core.

When an alternating voltage is applied to the primary, the resulting current produces an alternating magnetic flux which links the secondary and induces an emf in it. The value of this emf depends on the number of turns in the secondary. We consider an ideal transformer in which the primary has negligible resistance and all the flux in the core links both primary and secondary windings. Let φ be the flux in each turn in the core at time *t* due to current in the primary when a voltage vₚ is applied to it.

Then the induced emf or voltage εₛ, in the secondary with Nₛ turns is

$$
\varepsilon_s = -N_s \frac{\mathrm{d}\phi}{\mathrm{d}t} \tag{7.45}
$$

The alternating flux φ also induces an emf, called back emf in the primary. This is

$$
\varepsilon_p = -N_p \frac{\mathrm{d}\phi}{\mathrm{d}t} \tag{7.46}
$$

But εₚ = vₚ. If this were not so, the primary current would be infinite since the primary has zero resistance (as assumed). If the secondary is an open circuit or the current taken from it is small, then to a good approximation

$$
\varepsilon_s = v_s
$$

where vₛ is the voltage across the secondary. Therefore, Eqs. (7.45) and (7.46) can be written as

$$
v_s = -N_s \frac{d\phi}{dt} \tag{7.45}
$$

$$
v_p = -N_p \frac{d\phi}{dt} \tag{7.46}
$$

From Eqs. [7.45 (a)] and [7.46 (a)], we have

$$
\frac{v_s}{v_p} = \frac{N_s}{N_p} \tag{7.47}
$$

Note that the above relation has been obtained using three assumptions: (i) the primary resistance and current are small; (ii) the same flux links both the primary and the secondary as very little flux escapes from the core, and (iii) the secondary current is small.

If the transformer is assumed to be 100% efficient (no energy losses), the power input is equal to the power output, and since *p* = *i v*,

$$
i_p v_p = i_s v_s \tag{7.48}
$$

Although some energy is always lost, this is a good approximation, since a well designed transformer may have an efficiency of more than 95%. Combining Eqs. (7.47) and (7.48), we have

$$
\frac{i_p}{i_s} = \frac{v_s}{v_p} = \frac{N_s}{N_p} \tag{7.49}
$$

Since *i* and *v* both oscillate with the same frequency as the ac source, Eq. (7.49) also gives the ratio of the amplitudes or rms values of corresponding quantities.

Now, we can see how a transformer affects the voltage and current. We have:

$$
V_s = \left( \frac{N_s}{N_p} \right) V_p \quad \text{and} \quad I_s = \left( \frac{N_p}{N_s} \right) I_p \tag{7.50}
$$

That is, if the secondary coil has a greater number of turns than the primary (Nₛ > Nₚ), the voltage is stepped up (Vₛ > Vₚ). This type of arrangement is called a *step-up transformer*. However, in this arrangement, there is less current in the secondary than in the primary (Nₚ/Nₛ < 1 and Iₛ < Iₚ). For example, if the primary coil of a transformer has 100 turns and the secondary has 200 turns, Nₛ/Nₚ = 2 and Nₚ/Nₛ=1/2. Thus, a 220V input at 10A will step-up to 440 V output at 5.0 A.

If the secondary coil has less turns than the primary (Nₛ < Nₚ), we have a *step-down transformer*. In this case, Vₛ < Vₚ and Iₛ > Iₚ. That is, the voltage is stepped down, or reduced, and the current is increased.

The equations obtained above apply to ideal transformers (without any energy losses). But in actual transformers, small energy losses do occur due to the following reasons:

- (i) *Flux Leakage*: There is always some flux leakage; that is, not all of the flux due to primary passes through the secondary due to poor design of the core or the air gaps in the core. It can be reduced by winding the primary and secondary coils one over the other.
- (ii) *Resistance of the windings*: The wire used for the windings has some resistance and so, energy is lost due to heat produced in the wire (*I*²R). In high current, low voltage windings, these are minimised by using thick wire.
- (iii) *Eddy currents*: The alternating magnetic flux induces eddy currents in the iron core and causes heating. The effect is reduced by using a laminated core.
- (iv) *Hysteresis*: The magnetisation of the core is repeatedly reversed by the alternating magnetic field. The resulting expenditure of energy in the core appears as heat and is kept to a minimum by using a magnetic material which has a low hysteresis loss.

The large scale transmission and distribution of electrical energy over long distances is done with the use of transformers. The voltage output of the generator is stepped-up (so that current is reduced and consequently, the *I*²*R* loss is cut down). It is then transmitted over long distances to an area sub-station near the consumers. There the voltage is stepped down. It is further stepped down at distributing sub-stations and utility poles before a power supply of 240 V reaches our homes.

## Summary

1. An alternating voltage *v* = vₘ sin ω*t* applied to a resistor *R* drives a current *i* = iₘ sinωt in the resistor, iₘ = vₘ/*R*. The current is in phase with the applied voltage.
2. For an alternating current *i* = iₘ sin ω*t* passing through a resistor *R*, the average power loss *P* (averaged over a cycle) due to joule heating is ( 1/2 )*i*ₘ²R. To express it in the same form as the dc power (*P* = *I*²R), a special value of current is used. It is called *root mean square* (rms) *current* and is donoted by *I*:

$$
I = \frac{i_m}{\sqrt{2}} = 0.707\, i_m
$$

Similarly, the *rms voltage* is defined by

$$
V = \frac{v_m}{\sqrt{2}} = 0.707\, v_m
$$

We have *P = IV = I*²*R*

3. An ac voltage *v* = vₘ sin ω*t* applied to a pure inductor *L*, drives a current in the inductor *i = i*ₘ sin (ω*t* – π/2), where iₘ = vₘ/X*<sub>L</sub>*. X<sub>L</sub> = ω*L* is called *inductive reactance*. The current in the inductor lags the voltage by π/2. The average power supplied to an inductor over one complete cycle is zero.

4. An ac voltage *v* = vₘ sinω*t* applied to a capacitor drives a current in the capacitor: *i = i*ₘ sin (ω*t* + π/2). Here,

$i_m = \dfrac{v_m}{X_C},\; X_C = \dfrac{1}{\omega C}$ is called *capacitive reactance*.

The current through the capacitor is π/2 ahead of the applied voltage. As in the case of inductor, the average power supplied to a capacitor over one complete cycle is zero.

5. For a series *RLC* circuit driven by voltage *v = v*ₘ sin ω*t*, the current is given by *i = i*ₘ sin (ω*t* + φ)

$$
\text{where}\qquad i_m = \frac{v_m}{\sqrt{R^2 + (X_C - X_L)^2}}
$$

$$
\phi = \tan^{-1} \frac{X_C - X_L}{R}
$$

$$
Z = \sqrt{R^2 + \left(X_C - X_L\right)^2}
$$

is called the *impedance* of the circuit. The average power loss over a complete cycle is given by

$$
P = V\, I \cos\phi
$$

The term cosφ is called the *power factor*.

6. In a purely inductive or capacitive circuit, cosφ = 0 and no power is dissipated even though a current is flowing in the circuit. In such cases, current is referred to as a *wattless current*.
7. The phase relationship between current and voltage in an ac circuit can be shown conveniently by representing voltage and current by rotating vectors called *phasors*. A phasor is a vector which rotates about the origin with angular speed ω. The magnitude of a phasor represents the amplitude or peak value of the quantity (voltage or current) represented by the phasor. The analysis of an ac circuit is facilitated by the use of a phasor diagram.
8. An interesting characteristic of a series RLC circuit is the phenomenon of *resonance*. The circuit exhibits resonance, i.e., the amplitude of the current is maximum at the resonant frequency, ω₀ = 1/√LC. The *quality factor Q* defined by *Q* = ω₀L/R = 1/ω₀CR is an indicator of the sharpness of the resonance, the higher value of *Q* indicating sharper peak in the current.
9. A circuit containing an inductor *L* and a capacitor *C* (initially charged) with no ac source and no resistors exhibits *free oscillations*. The charge *q* of the capacitor satisfies the equation of simple harmonic motion:

$$
\frac{\mathrm{d}^2 q}{dt^2} + \frac{1}{LC} q = 0
$$

and therefore, the frequency ω of free oscillation is ω₀ = 1/√*LC*. The energy in the system oscillates between the capacitor and the inductor but their sum or the total energy is constant in time.

10. A transformer consists of an iron core on which are bound a primary coil of Nₚ turns and a secondary coil of Nₛ turns. If the primary coil is connected to an ac source, the primary and secondary voltages are related by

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
| rms voltage | $V$ | $[\mathrm{M\,L^{2}\,T^{-3}\,A^{-1}}]$ | V | $V = \frac{v_m}{\sqrt{2}}$, $v_m$ is the amplitude of the ac voltage. |
| rms current | $I$ | [A] | A | $I = \frac{i_m}{\sqrt{2}}$, $i_m$ is the amplitude of the ac current. |
| Reactance: |  |  |  |  |
| Inductive | $X_{\mathrm{L}}$ | $[\mathrm{M\,L^{2}\,T^{-3}\,A^{-2}}]$ |  | $X_{\mathrm{L}} = \omega L$ |
| Capacitive | $X_{\mathrm{C}}$ | $[\mathrm{M\,L^{2}\,T^{-3}\,A^{-2}}]$ |  | $X_{\mathrm{C}} = 1/\omega C$ |
| Impedance | $Z$ | $[\mathrm{M\,L^{2}\,T^{-3}\,A^{-2}}]$ |  | Depends on elements present in the circuit. |
| Resonant frequency | $\omega_{\mathrm{r}}$ or $\omega_0$ | $[\mathrm{T^{-1}}]$ | Hz | $\omega_0 = \frac{1}{\sqrt{LC}}$ for a series $*RLC*$ circuit |
| Quality factor | $Q$ | Dimensionless |  | $Q = \frac{\omega_0 L}{R} = \frac{1}{\omega_0 C R}$ for a series $*RLC*$ circuit. |
| Power factor |  | Dimensionless |  | $= \cos\phi$, $\phi$ is the phase difference between voltage applied and current in the circuit. |

### POINTS TO PONDER

1. When a value is given for ac voltage or current, it is ordinarily the rms value. The voltage across the terminals of an outlet in your room is normally 240 V. This refers to the *rms* value of the voltage. The amplitude of this voltage is vₘ = √2*V* = √2(240) = 340 V
2. The power rating of an element used in ac circuits refers to its average power rating.
3. The power consumed in an ac circuit is never negative.
4. Both alternating current and direct current are measured in amperes. But how is the ampere defined for an alternating current? It cannot be derived from the mutual attraction of two parallel wires carrying ac currents, as the dc ampere is derived. An ac current changes direction

with the source frequency and the attractive force would average to zero. Thus, the ac ampere must be defined in terms of some property that is independent of the direction of the current. Joule heating is such a property, and there is one ampere of *rms* value of alternating current in a circuit if the current produces the same average heating effect as one ampere of dc current would produce under the same conditions.

5. In an ac circuit, while adding voltages across different elements, one should take care of their phases properly. For example, if *V<sub>R</sub>* and *V<sub>C</sub>* are voltages across *R* and *C*, respectively in an *RC* circuit, then the total voltage across *RC* combination is

$$
V_{RC} = \sqrt{V_R^2 + V_C^2}
$$

and not *Vr* *+ V<sub>C</sub>* since *V<sub>C</sub>* is π/2 out of phase of *V<sub>R</sub>*.

6. Though in a phasor diagram, voltage and current are represented by vectors, these quantities are not really vectors themselves. They are scalar quantities. It so happens that the amplitudes and phases of harmonically varying scalars combine mathematically in the same way as do the projections of rotating vectors of corresponding magnitudes and directions. The ‘rotating vectors’ that represent harmonically varying scalar quantities are introduced only to provide us with a simple way of adding these quantities using a rule that we already know as the law of vector addition.
7. There are no power losses associated with pure capacitances and pure inductances in an ac circuit. The only element that dissipates energy in an ac circuit is the resistive element.
8. In a *RLC* circuit, resonance phenomenon occur when *X<sub>L</sub>* *= X<sub>C</sub>* or

$$
\omega_0 = \frac{1}{\sqrt{LC}}
$$

. For resonance to occur, the presence of both *L* and C elements in the circuit is a must. With only one of these (*L* or *C*) elements, there is no possibility of voltage cancellation and hence, no resonance is possible. 9. The power factor in a *RLC* circuit is a measure of how close the circuit is to expending the maximum power. 10. In generators and motors, the roles of input and output are reversed. In a motor, electric energy is the input and mechanical energy is the output. In a generator, mechanical energy is the input and electric energy is the output. Both devices simply transform energy from one form to another. 11. A transformer (step-up) changes a low-voltage into a high-voltage. This does not violate the law of conservation of energy. The current is reduced by the same proportion. 12. The choice of whether the description of an oscillatory motion is by means of sines or cosines or by their linear combinations is unimportant, since changing the zero-time position transforms the one to the other.

## Exercises

**7.1** A 100 Ω resistor is connected to a 220 V, 50 Hz ac supply.

   (a) What is the rms value of current in the circuit?

   (b) What is the net power consumed over a full cycle?

**7.2** (a) The peak voltage of an ac supply is 300 V. What is the rms voltage?
(b) The rms value of current in an ac circuit is 10 A. What is the peak current?

**7.3** A 44 mH inductor is connected to 220 V, 50 Hz ac supply. Determine the rms value of the current in the circuit.

**7.4** A 60 µF capacitor is connected to a 110 V, 60 Hz ac supply. Determine the rms value of the current in the circuit.

**7.5** In Exercises 7.3 and 7.4, what is the net power absorbed by each circuit over a complete cycle. Explain your answer.

**7.6** Obtain the resonant frequency ωᵣ of a series *LCR* circuit with *L* = 2.0H, *C* = 32 µF and *R* = 10 Ω. What is the *Q*-value of this circuit?

**7.7** A charged 30 µF capacitor is connected to a 27 mH inductor. What is the angular frequency of free oscillations of the circuit?

**7.8** Suppose the initial charge on the capacitor in Exercise 7.7 is 6 mC. What is the total energy stored in the circuit initially? What is the total energy at later time?

**7.9** A series *LCR* circuit with *R* = 20 Ω, *L* = 1.5 H and *C* = 35 µF is connected to a variable-frequency 200 V ac supply. When the frequency of the supply equals the natural frequency of the circuit, what is the average power transferred to the circuit in one complete cycle?

**7.10** A radio can tune over the frequency range of a portion of MW broadcast band: (800 kHz to 1200 kHz). If its *LC* circuit has an effective inductance of 200 µH, what must be the range of its variable capacitor? [*Hint*: For tuning, the natural frequency i.e., the frequency of free oscillations of the *LC* circuit should be equal to the frequency of the radiowave.]

**7.11** Figure 7.21 shows a series LCR circuit connected to a variable frequency 230 V source. L = 5.0 H, C = 80µF, R = 40 Ω.

   (a) Determine the source frequency which drives the circuit in resonance.

   (b) Obtain the impedance of the circuit and the amplitude of current at the resonating frequency.

   (c) Determine the rms potential drops across the three elements of the circuit. Show that the potential drop across the LC combination is zero at the resonating frequency.

![FIGURE 7.21](https://d30lmobgrc5gb8.cloudfront.net/general/13112026/ncert/2022-23/PHY12O/ch07/p266_fig01_13112026.png)

**FIGURE 7.21**

### ADDITIONAL EXERCISES

**7.12** An LC circuit contains a 20 mH inductor and a 50 µF capacitor with an initial charge of 10 mC. The resistance of the circuit is negligible. Let the instant the circuit is closed be t = 0.

   (a) What is the total energy stored initially? Is it conserved during LC oscillations?

   (b) What is the natural frequency of the circuit?

   (c) At what time is the energy stored (i) completely electrical (i.e., stored in the capacitor)? (ii) completely magnetic (i.e., stored in the inductor)?

   (d) At what times is the total energy shared equally between the inductor and the capacitor?

   (e) If a resistor is inserted in the circuit, how much energy is eventually dissipated as heat?

**7.13** A coil of inductance 0.50 H and resistance 100 Ω is connected to a 240 V, 50 Hz ac supply.

   (a) What is the maximum current in the coil?

   (b) What is the time lag between the voltage maximum and the current maximum?

**7.14** Obtain the answers

   (a) to

   (b) in Exercise 7.13 if the circuit is connected to a high frequency supply (240 V, 10 kHz). Hence, explain the statement that at very high frequency, an inductor in a circuit nearly amounts to an open circuit. How does an inductor behave in a dc circuit after the steady state?

**7.15** A 100 µF capacitor in series with a 40 Ω resistance is connected to a 110 V, 60 Hz supply.

   (a) What is the maximum current in the circuit?

   (b) What is the time lag between the current maximum and the voltage maximum?

**7.16** Obtain the answers to

   (a) and

   (b) in Exercise 7.15 if the circuit is connected to a 110 V, 12 kHz supply? Hence, explain the statement that a capacitor is a conductor at very high frequencies. Compare this behaviour with that of a capacitor in a dc circuit after the steady state.

**7.17** Keeping the source frequency equal to the resonating frequency of the series *LCR* circuit, if the three elements, *L, C* and *R* are arranged in parallel, show that the total current in the parallel *LCR* circuit is minimum at this frequency. Obtain the current rms value in each branch of the circuit for the elements and source specified in Exercise 7.11 for this frequency.

**7.18** A circuit containing a 80 mH inductor and a 60 µF capacitor in series is connected to a 230 V, 50 Hz supply. The resistance of the circuit is negligible.

   (a) Obtain the current amplitude and rms values.

   (b) Obtain the rms values of potential drops across each element.

   (c) What is the average power transferred to the inductor?

   (d) What is the average power transferred to the capacitor?

   (e) What is the total average power absorbed by the circuit? [‘Average’ implies ‘averaged over one cycle’.]

**7.19** Suppose the circuit in Exercise 7.18 has a resistance of 15 Ω. Obtain the average power transferred to each element of the circuit, and the total power absorbed.

**7.20** A series LCR circuit with L = 0.12 H, C = 480 nF, R = 23 Ω is connected to a 230 V variable frequency supply.

   (a) What is the source frequency for which current amplitude is maximum. Obtain this maximum value.

   (b) What is the source frequency for which average power absorbed by the circuit is maximum. Obtain the value of this maximum power.

   (c) For which frequencies of the source is the power transferred to the circuit half the power at resonant frequency? What is the current amplitude at these frequencies?

   (d) What is the Q-factor of the given circuit?

**7.21** Obtain the resonant frequency and *Q*-factor of a series *LCR* circuit with *L* = 3.0 H, *C* = 27 µF, and *R* = 7.4 Ω. It is desired to improve the sharpness of the resonance of the circuit by reducing its ‘full width at half maximum’ by a factor of 2. Suggest a suitable way.

**7.22** Answer the following questions:

   (a) In any ac circuit, is the applied instantaneous voltage equal to the algebraic sum of the instantaneous voltages across the series elements of the circuit? Is the same true for rms voltage?

   (b) A capacitor is used in the primary circuit of an induction coil.

   (c) An applied voltage signal consists of a superposition of a dc voltage and an ac voltage of high frequency. The circuit consists of an inductor and a capacitor in series. Show that the dc signal will appear across C and the ac signal across L.

   (d) A choke coil in series with a lamp is connected to a dc line. The lamp is seen to shine brightly. Insertion of an iron core in the choke causes no change in the lamp’s brightness. Predict the corresponding observations if the connection is to an ac line.

   (e) Why is choke coil needed in the use of fluorescent tubes with ac mains? Why can we not use an ordinary resistor instead of the choke coil?

**7.23** A power transmission line feeds input power at 2300 V to a step-down transformer with its primary windings having 4000 turns. What should be the number of turns in the secondary in order to get output power at 230 V?

**7.24** At a hydroelectric power plant, the water pressure head is at a height of 300 m and the water flow available is 100 m³*s*⁻¹. If the turbine generator efficiency is 60%, estimate the electric power available from the plant (*g* = 9.8 ms⁻²).

**7.25** A small town with a demand of 800 kW of electric power at 220 V is situated 15 km away from an electric plant generating power at 440 V. The resistance of the two wire line carrying power is 0.5 Ω per km. The town gets power from the line through a 4000-220 V step-down transformer at a sub-station in the town.

   (a) Estimate the line power loss in the form of heat.

   (b) How much power must the plant supply, assuming there is negligible power loss due to leakage?

   (c) Characterise the step up transformer at the plant.

**7.26** Do the same exercise as above with the replacement of the earlier transformer by a 40,000-220 V step-down transformer (Neglect, as before, leakage losses though this may not be a good assumption any longer because of the very high voltage transmission involved). Hence, explain why high voltage transmission is preferred?
