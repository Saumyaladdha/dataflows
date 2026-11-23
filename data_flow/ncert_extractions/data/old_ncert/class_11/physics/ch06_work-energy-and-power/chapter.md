# Work, Energy and Power

*Physics · Class 11 · old NCERT · chapter 6 · reprint 2022-23*

*Printed pages 115–140*

- *6.1 Introduction*
- *6.2 Notions of work and kinetic energy : The work-energy theorem*
- *6.3 Work*
- *6.4 Kinetic energy*
- *6.5 Work done by a variable force*
- *6.6 The work-energy theorem for a variable force*
- *6.7 The concept of potential energy*
- *6.8 The conservation of mechanical energy*
- *6.9 The potential energy of a spring*
- *6.10 Various forms of energy : the law of conservation of energy*
- *6.11 Power*
- *6.12 Collisions*
- *Summary Points to ponder Exercises Additional exercises Appendix 6.1*

**Chapter Six**

## 6.1 INTRODUCTION

The terms ‘work’, ‘energy’ and ‘power’ are frequently used in everyday language. A farmer ploughing the field, a construction worker carrying bricks, a student studying for a competitive examination, an artist painting a beautiful landscape, all are said to be working. In physics, however, the word ‘Work’ covers a definite and precise meaning. Somebody who has the capacity to work for 14-16 hours a day is said to have a large stamina or energy. We admire a long distance runner for her stamina or energy. Energy is thus our capacity to do work. In Physics too, the term ‘energy’ is related to work in this sense, but as said above the term ‘work’ itself is defined much more precisely. The word ‘power’ is used in everyday life with different shades of meaning. In karate or boxing we talk of ‘powerful’ punches. These are delivered at a great speed. This shade of meaning is close to the meaning of the word ‘power’ used in physics. We shall find that there is at best a loose correlation between the physical definitions and the physiological pictures these terms generate in our minds. The aim of this chapter is to develop an understanding of these three physical quantities. Before we proceed to this task, we need to develop a mathematical prerequisite, namely the scalar product of two vectors.

### 6.1.1 The Scalar Product

We have learnt about vectors and their use in Chapter 4. Physical quantities like displacement, velocity, acceleration, force etc. are vectors. We have also learnt how vectors are added or subtracted. We now need to know how vectors are multiplied. There are two ways of multiplying vectors which we shall come across : one way known as the scalar product gives a scalar from two vectors and the other known as the vector product produces a new vector from two vectors. We shall look at the vector product in Chapter 7. Here we take up the scalar product of two vectors. The scalar product or dot product of any two vectors **A** and **B**, denoted as A·B (read **A** dot **B**) is defined as

$$
\mathbf{A} \cdot \mathbf{B} = A\, B \cos \theta \tag{6.1a}
$$

where θ is the angle between the two vectors as shown in Fig. 6.1(a). Since *A, B* and cos θ are scalars, the dot product of **A** and **B** is a scalar quantity. Each vector, **A** and **B**, has a direction but their scalar product does not have a direction.

From Eq. (6.1a), we have

$$
\mathbf{A} \cdot \mathbf{B} = A\,(B \cos \theta) \\ = B\,(A \cos \theta)
$$

Geometrically, *B* cos θ is the projection of **B** onto **A** in Fig.6.1 (b) and *A* cos θ is the projection of **A** onto **B** in Fig. 6.1 (c). So, **A.B** is the product of the magnitude of **A** and the component of **B** along **A**. Alternatively, it is the product of the magnitude of **B** and the component of **A** along **B**.

Equation (6.1a) shows that the scalar product follows the commutative law :

$$
\mathbf{A} \cdot \mathbf{B} = \mathbf{B} \cdot \mathbf{A}
$$

Scalar product obeys the **distributive law**:

$$
\mathbf{A} \cdot (\mathbf{B} + \mathbf{C}) = \mathbf{A} \cdot \mathbf{B} + \mathbf{A} \cdot \mathbf{C}
$$

Further,

where λ is a real number.

The proofs of the above equations are left to you as an exercise.

For unit vectors î, ĵ, k̂ we have

$$
\hat{\mathbf{i}} \cdot \hat{\mathbf{i}} = \hat{\mathbf{j}} \cdot \hat{\mathbf{j}} = \hat{\mathbf{k}} \cdot \hat{\mathbf{k}} = 1 \\ \hat{\mathbf{i}} \cdot \hat{\mathbf{j}} = \hat{\mathbf{j}} \cdot \hat{\mathbf{k}} = \hat{\mathbf{k}} \cdot \hat{\mathbf{i}} = 0
$$

Given two vectors

$$
\mathbf{A} = A_x\hat{\mathbf{i}} + A_y\hat{\mathbf{j}} + A_z\hat{\mathbf{k}} \\ \mathbf{B} = B_x\hat{\mathbf{i}} + B_y\hat{\mathbf{j}} + B_z\hat{\mathbf{k}}
$$

their scalar product is

$$
\mathbf{A} \cdot \mathbf{B} = \left( A_x \hat{\mathbf{i}} + A_y \hat{\mathbf{j}} + A_z \hat{\mathbf{k}} \right) \cdot \left( B_x \hat{\mathbf{i}} + B_y \hat{\mathbf{j}} + B_z \hat{\mathbf{k}} \right) \\ = A_x B_x + A_y B_y + A_z B_z \tag{6.1b}
$$

From the definition of scalar product and (Eq. 6.1b) we have :

$$
\mathbf{A} \cdot \mathbf{A} = A_x A_x + A_y A_y + A_z A_z
$$

$$
A^{2} = A_{x}^{2} + A_{y}^{2} + A_{z}^{2} \tag{6.1c}
$$

since **A.A** = |**A** ||**A**| cos 0 = *A*².

(ii) **A.B** = 0, if **A** and **B** are perpendicular.

***Example 6.1*** Find the angle between force F = (3î + 4ĵ - 5k̂) unit and displacement d = (5î + 4ĵ + 3k̂) unit. Also find the projection of F on d.

$$
\begin{aligned}\textbf{Answer}\ \mathbf{F}\cdot\mathbf{d} &= F_x d_x + F_y d_y + F_z d_z \\ &= 3\ (5) + 4\ (4) + (-\,5)\ (3) \\ &= 16 \text{ unit} \\ \text{Hence } \mathbf{F}\cdot\mathbf{d} &= F\,d\ \cos\theta = 16 \text{ unit} \\ \text{Now } \mathbf{F}\cdot\mathbf{F} &= F^2 = F_x^2 + F_y^2 + F_z^2 \\ &= 9 + 16 + 25 \\ &= 50 \text{ unit} \\ \text{and } \mathbf{d}\cdot\mathbf{d} &= d^2 = d_x^2 + d_y^2 + d_z^2 \\ &= 25 + 16 + 9 \\ &= 50 \text{ unit} \\ \therefore\ \cos\theta &= \frac{16}{\sqrt{50}\sqrt{50}} = \frac{16}{50} = 0.32\,, \\ & \theta = \cos^{-1}\ 0.32 \end{aligned}
$$

![Fig. 6.1 (a) The scalar product of two vectors A and B is a scalar : A.B = A B cos θ. (b) B cos θ is the projection of B onto A. (c) A cos θ is the projection of A onto B.](https://d30lmobgrc5gb8.cloudfront.net/general/14112026/ncert/2022-23/PHY11O/ch06/p115_fig01-fca4fc0c_14112026.png)

**Fig. 6.1** (a) *The scalar product of two vectors* **A** *and* **B** *is a scalar* : **A.B** *= A B* cos θ. (b) *B* cos θ *is the projection of* **B** *onto* **A**. (c) *A cos* θ *is the projection of* **A** *onto* **B**.

## 6.2 NOTIONS OF WORK AND KINETIC ENERGY: THE WORK-ENERGY THEOREM

The following relation for rectilinear motion under constant acceleration *a* has been encountered in Chapter 3,

$$
v^2 - u^2 = 2\, as \tag{6.2}
$$

where *u* and *v* are the initial and final speeds and *s* the distance traversed. Multiplying both sides by *m*/*2*, we have

$$
\frac{1}{2} m v^{2} - \frac{1}{2} m u^{2} = m a s = F s \tag{6.2a}
$$

where the last step follows from Newton’s Second Law. We can generalise Eq. (6.2) to three dimensions by employing vectors

$$
v^2 - u^2 = 2\, \mathbf{a}.\mathbf{d}
$$

Here **a** and **d** are acceleration and displacement vectors of the object respectively.

Once again multiplying both sides by *m*/*2* , we obtain

$$
\frac{1}{2}mv^{2} - \frac{1}{2}mu^{2} = m\,\mathbf{a}.\mathbf{d} = \mathbf{F}.\mathbf{d} \tag{6.2b}
$$

The above equation provides a motivation for the definitions of work and kinetic energy. The left side of the equation is the difference in the quantity ‘half the mass times the square of the speed’ from its initial value to its final value. We call each of these quantities the ‘kinetic energy’, denoted by *K*. The right side is a product of the displacement and the component of the force along the displacement. This quantity is called ‘work’ and is denoted by *W*. Eq. (6.2b) is then

$$
K_f - K_i = W \tag{6.3}
$$

where Kᵢ and K*<sub>f</sub>* are respectively the initial and final kinetic energies of the object. Work refers to the force and the displacement over which it acts. **Work is done by a force on the body over a certain displacement**.

Equation (6.2) is also a special case of the work-energy (WE) theorem : **The change in kinetic energy of a particle is equal to the work done on it by the net force**. We shall generalise the above derivation to a varying force in a later section.

***Example 6.2*** It is well known that a raindrop falls under the influence of the downward gravitational force and the opposing resistive force. The latter is known

to be proportional to the speed of the drop but is otherwise undetermined. Consider a drop of mass 1.00 g falling from a height 1.00 km. It hits the ground with a speed of 50.0 m s⁻¹. (a) What is the work done by the gravitational force ? What is the work done by the unknown resistive force?

***Answer*** (a) The change in kinetic energy of the drop is

$$
\Delta K = \frac{1}{2} m v^{2} - 0 \\ = \frac{1}{2} \times 10^{-3} \times 50 \times 50 \\ = 1.25 \mathrm{~J}
$$

where we have assumed that the drop is initially at rest.

Assuming that *g* is a constant with a value 10 m/s², the work done by the gravitational force is,

$$
\begin{aligned} W_g &= mgh \\ &= 10^{-3} \times 10 \times 10^{3} \\ &= 10.0 \text{ J} \end{aligned}
$$

(b) From the work-energy theorem

$$
\Delta K = W_g + W_r
$$

where Wᵣ is the work done by the resistive force on the raindrop. Thus

$$
\begin{aligned} W_r &= \Delta K - W_g \\ &= 1.25 - 10 \\ &= -8.75 \text{ J} \end{aligned}
$$

is negative.

## 6.3 WORK

As seen earlier, work is related to force and the displacement over which it acts. Consider a constant force **F** acting on an object of mass *m*. The object undergoes a displacement **d** in the positive *x*-direction as shown in Fig. 6.2.

![Fig. 6.2 An object undergoes a displacement d under the influence of the force F.](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p116_fig01_06112026.png)

***Fig. 6.2*** *An object undergoes a displacement* **d** *under the influence of the force* **F**.

**The work done by the force is defined to be the product of component of the force in the direction of the displacement and the magnitude of this displacement**. Thus

$$
W = (F \cos \theta) d = \mathbf{F} . \mathbf{d} \tag{6.4}
$$

We see that if there is no displacement, there is no work done even if the force is large. Thus, when you push hard against a rigid brick wall, the force you exert on the wall does no work. Yet your muscles are alternatively contracting and relaxing and internal energy is being used up and you do get tired. Thus, the meaning of work in physics is different from its usage in everyday language.

- No work is done if :
- (i) the displacement is zero as seen in the example above. A weightlifter holding a 150 kg mass steadily on his shoulder for 30 s does no work on the load during this time.
- (ii) the force is zero. A block moving on a smooth horizontal table is not acted upon by a horizontal force (since there is no friction), but may undergo a large displacement.
- (iii) the force and displacement are mutually perpendicular. This is so since, for θ = π/2 rad (= 90°), cos (π/2) = 0. For the block moving on a smooth horizontal table, the gravitational force *mg* does no work since it acts at right angles to the displacement. If we assume that the moon’s orbits around the earth is perfectly circular then the earth’s gravitational force does no work. The moon’s instantaneous displacement is tangential while the earth’s force is radially inwards and θ = π/2.

Work can be both positive and negative. If θ is between 0° and 90°, cos θ in Eq. (6.4) is positive. If θ is between 90° and 180°, cos θ is negative. In many examples the frictional force opposes displacement and θ = 180°. Then the work done by friction is negative (cos 180° = –1).

From Eq. (6.4) it is clear that work and energy have the same dimensions, [ML²T⁻²]. The SI unit of these is joule (J), named after the famous British physicist James Prescott Joule (1811-1869). Since work and energy are so widely used as physical concepts, alternative units abound and some of these are listed in Table 6.1.

**Table 6.1 Alternative Units of Work/Energy in J**

| erg | 10⁻⁷ J |
| --- | --- |
| electron volt (eV) | 1.6×10⁻¹⁹ J |
| calorie (cal) | 4.186 J |
| kilowatt hour (kWh) | 3.6×10⁶ J |

***Example 6.3*** A cyclist comes to a skidding stop in 10 m. During this process, the force on the cycle due to the road is 200 N and is directly opposed to the motion. (a) How much work does the road do on the cycle ? (b) How much work does the cycle do on the road ?

***Answer*** Work done on the cycle by the road is the work done by the stopping (frictional) force on the cycle due to the road.

(a) The stopping force and the displacement make an angle of 180° (π rad) with each other. Thus, work done by the road,

$$
\begin{aligned} W_r &= Fd\cos\theta \\ &= 200 \times 10 \times \cos \pi \\ &= -2000 \text{ J} \end{aligned}
$$

It is this negative work that brings the cycle to a halt in accordance with WE theorem.

(b) From Newton’s Third Law an equal and opposite force acts on the road due to the cycle. Its magnitude is 200 N. However, the road undergoes no displacement. Thus, work done by cycle on the road is zero.

The lesson of Example 6.3 is that though the force on a body A exerted by the body B is always equal and opposite to that on B by A (Newton’s Third Law); the work done on A by B is not necessarily equal and opposite to the work done on B by A.

## 6.4 KINETIC ENERGY

As noted earlier, if an object of mass *m* has velocity **v**, its kinetic energy *K* is

$$
K = \frac{1}{2} m \, \mathbf{v}.\mathbf{v} = \frac{1}{2} m v^{2} \tag{6.5}
$$

Kinetic energy is a scalar quantity. The kinetic energy of an object is a measure of the work an object can do by the virtue of its motion. This notion has been intuitively known for a long time. The kinetic energy of a fast flowing stream has been used to grind corn. Sailing ships employ the kinetic energy of the wind. Table 6.2 lists the kinetic energies for various objects.

**Table 6.2 Typical kinetic energies (K)**

| Object | Mass (kg) | Speed (m s⁻¹) | K (J) |
| --- | --- | --- | --- |
| Car | 2000 | 25 | 6.3×10⁵ |
| Running athlete | 70 | 10 | 3.5×10³ |
| Bullet | 5×10⁻² | 200 | 10³ |
| Stone dropped from 10 m | 1 | 14 | 10² |
| Rain drop at terminal speed | 3.5×10⁻⁵ | 9 | 1.4×10⁻³ |
| Air molecule | ≃10⁻²⁶ | 500 | ≃ 10⁻²¹ |

***Example 6.4*** In a ballistics demonstration a police officer fires a bullet of mass 50.0 g with speed 200 m s⁻¹ (see Table 6.2) on soft plywood of thickness 2.00 cm. The bullet emerges with only 10% of its initial kinetic energy. What is the emergent speed of the bullet ?

***Answer*** The initial kinetic energy of the bullet is *mv*²/2 = 1000 J. It has a final kinetic energy of 0.1×1000 = 100 J. If *v<sub>f</sub>* is the emergent speed of the bullet,

$$
\frac{1}{2} m v_f^2 = 100 \text{ J} \\ v_f = \sqrt{\frac{2 \times 100 \text{ J}}{0.05 \text{ kg}}} \\ = 63.2 \text{ m s}^{-1}
$$

**The speed is reduced by approximately 68% (not 90%)**.

## 6.5 WORK DONE BY A VARIABLE FORCE

A constant force is rare. It is the variable force, which is more commonly encountered. Fig. 6.3 is a plot of a varying force in one dimension.

If the displacement ∆*x* is small, we can take the force *F* (*x*) as approximately constant and the work done is then

$$
\Delta W = F(x) \Delta x
$$

This is illustrated in Fig. 6.3(a). Adding successive rectangular areas in Fig. 6.3(a) we get the total work done as

$$
W \cong \sum_{x_i}^{x_f} F(x) \Delta x \tag{6.6}
$$

where the summation is from the initial position xᵢ to the final position *x<sub>f</sub>*.

If the displacements are allowed to approach zero, then the number of terms in the sum increases without limit, but the sum approaches a definite value equal to the area under the curve in Fig. 6.3(b). Then the work done is

$$
\begin{aligned} W &= \lim_{\Delta x \to 0} \sum_{x_i}^{x_f} F(x) \Delta x \\ &= \int_{x_i}^{x_f} F(x)\, \mathrm{d}x \end{aligned} \tag{6.7}
$$

where ‘*lim*’ stands for the limit of the sum when ∆*x* tends to zero. Thus, for a varying force the work done can be expressed as a definite integral of force over displacement (see also Appendix 3.1).

![Fig. 6.3(a)](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p118_fig02_06112026.png)

***Fig. 6.3(a)***

![Fig. 6.3 (a) The shaded rectangle represents the work done by the varying force F(x), over the small displacement ∆x, ∆W = F(x) ∆x. (b) adding the areas of all the rectangles we find that for ∆x → 0, the area under the curve is exactly equal to the work done by F(x).](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p119_fig01_06112026.png)

***Fig. 6.3*** *(a) The shaded rectangle represents the work done by the varying force F*(*x*), *over the small displacement* ∆*x*, ∆*W = F*(*x*) ∆*x. (b) adding the areas of all the rectangles we find that for* ∆*x* → 0, *the area under the curve is exactly equal to the work done by F*(*x*).

***Example 6.5*** A woman pushes a trunk on a railway platform which has a rough surface. She applies a force of 100 N over a distance of 10 m. Thereafter, she gets progressively tired and her applied force reduces linearly with distance to 50 N. The total distance through which the trunk has been moved is 20 m. Plot the force applied by the woman and the frictional force, which is 50 N versus displacement. Calculate the work done by the two forces over 20 m.

![Fig. 6.4 Plot of the force F applied by the woman and the opposing frictional force f versus displacement.](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p119_fig02_06112026.png)

***Fig. 6.4*** *Plot of the force F applied by the woman and the opposing frictional force f* versus displacement.

***Answer***

The plot of the applied force is shown in Fig. 6.4. At *x* = 20 m, *F* = 50 N (≠ 0). We are given that the frictional force *f* is |**f**|= 50 N. It opposes motion and acts in a direction opposite to **F**. It is therefore, shown on the negative side of the force axis.

The work done by the woman is

$$
W_{F} \rightarrow \text{area of the rectangle ABCD} + \text{area of the trapezium CEID} \\ W_{F} = 100 \times 10 + \frac{1}{2}(100 + 50) \times 10 \\ = 1000 + 750 \\ = 1750 \text{ J}
$$

The work done by the frictional force is

$$
\begin{aligned} & W_f \rightarrow \text{area of the rectangle AGHI} \\ & W_f = (-50) \times 20 \\ & \quad = -\,1000 \text{ J} \end{aligned}
$$

The area on the negative side of the force axis has a negative sign.

## 6.6 THE WORK-ENERGY THEOREM FOR A VARIABLE FORCE

We are now familiar with the concepts of work and kinetic energy to prove the work-energy theorem for a variable force. We confine ourselves to one dimension. The time rate of change of kinetic energy is

$$
\begin{aligned} \frac{\mathrm{d}K}{\mathrm{d}t} &= \frac{\mathrm{d}}{\mathrm{d}t}\left(\frac{1}{2} m\, v^{2}\right) \\ &= m \frac{\mathrm{d}v}{\mathrm{d}t} v \\ &= F\, v \quad \text{(from Newton's Second Law)} \\ &= F \frac{\mathrm{d}x}{\mathrm{d}t} \end{aligned}
$$

Thus

$$
\mathrm{d}K = F\mathrm{d}x
$$

Integrating from the initial position (*x*ᵢ) to final position ( x*<sub>f</sub>* ), we have

$$
\int_{K_i}^{K_f} \mathrm{d}K = \int_{x_i}^{x_f} F \mathrm{d}x
$$

where, Kᵢ and K*<sub>f</sub>* are the initial and final kinetic energies corresponding to *x*ᵢ and x<sub>f</sub>.

$$
K_f - K_i = \int_{x_i}^{x_f} F\mathrm{d}x \tag{6.8a}
$$

From Eq. (6.7), it follows that

$$
K_f - K_i = W \tag{6.8b}
$$

Thus, the WE theorem is proved for a variable force.

While the WE theorem is useful in a variety of problems, it does not, in general, incorporate the complete dynamical information of Newton’s second law. It is an integral form of Newton’s second law. Newton’s second law is a relation between acceleration and force at any instant of time. Work-energy theorem involves an integral over an interval of time. In this sense, the temporal (time) information contained in the statement of Newton’s second law is ‘integrated over’ and is not available explicitly. Another observation is that Newton’s second law for two or three dimensions is in vector form whereas the work-energy theorem is in scalar form. In the scalar form, information with respect to directions contained in Newton’s second law is not present.

***Example 6.6*** A block of mass *m* = 1 kg, moving on a horizontal surface with speed vᵢ = 2 m s⁻¹ enters a rough patch ranging from *x* = 0.10 m to *x* = 2.01 m. The retarding force Fᵣ on the block in this range is inversely proportional to *x* over this range,

$$
F_r = \frac{-k}{x} \text{ for } 0.1 < x < 2.01 \text{ m} \\ = 0 \text{ for } x < 0.1\text{m and } x > 2.01 \text{ m}
$$

where *k = 0.5* J. What is the final kinetic energy and speed *v<sub>f</sub>* of the block as it crosses this patch ?

***Answer*** From Eq. (6.8a)

$$
\begin{aligned} K_f &= K_i + \int_{0.1}^{2.01} \frac{(-k)}{x} \mathrm{d}x \\ &= \frac{1}{2} m v_i^2 - k \ln (x) \Big|_{0.1}^{2.01} \\ &= \frac{1}{2} m v_i^2 - k \ln (2.01/0.1) \\ &= 2 - 0.5 \ln (20.1) \\ &= 2 - 1.5 = 0.5 \mathrm{~J} \\ v_f &= \sqrt{2K_f / m} = 1 \mathrm{~m~s}^{-1} \end{aligned}
$$

Here, note that ln is a symbol for the natural logarithm to the base *e* and not the logarithm to the base 10 [ln X = logₑ X = 2.303 log₁₀ X].

## 6.7 THE CONCEPT OF POTENTIAL ENERGY

The word potential suggests possibility or capacity for action. The term potential energy brings to one’s mind ‘stored’ energy. A stretched bow-string possesses potential energy. When it is released, the arrow flies off at a great speed. The earth’s crust is not uniform, but has discontinuities and dislocations that are called fault lines. These fault lines in the earth’s crust are like ‘compressed springs’. They possess a large amount of potential energy. An earthquake results when these fault lines readjust. Thus, potential energy is the ‘stored energy’ by virtue of the position or configuration of a body. The body left to itself releases this stored energy in the form of kinetic energy. Let us make our notion of potential energy more concrete.

The gravitational force on a ball of mass *m* is *mg* . *g* may be treated as a constant near the earth surface. By ‘near’ we imply that the height *h* of the ball above the earth’s surface is very small compared to the earth’s radius *R<sub>E</sub>* (*h <<R<sub>E</sub>*) so that we can ignore the variation of *g* near the earth’s surface*****. In what follows we have taken the upward direction to be positive. Let us raise the ball up to a height *h*. The work done by the external agency against the gravitational force is *mgh*. This work gets stored as potential energy. Gravitational potential energy of an object, as a function of the height *h*, is denoted by *V*(*h*) and it is the negative of work done by the gravitational force in raising the object to that height.

$$
V (h) = mgh
$$

If *h* is taken as a variable, it is easily seen that the gravitational force *F* equals the negative of the derivative of *V*(*h*) with respect to *h*. Thus,

$$
F = -\frac{\mathrm{d}}{\mathrm{d}h} V(h) = -m g
$$

The negative sign indicates that the gravitational force is downward. When released, the ball comes down with an increasing speed. Just before it hits the ground, its speed is given by the kinematic relation,

$$
v^2 = 2gh
$$

This equation can be written as

$$
\frac{1}{2} m v^{2} = m g h
$$

which shows that the gravitational potential energy of the object at height *h*, when the object is released, manifests itself as kinetic energy of the object on reaching the ground.

Physically, the notion of potential energy is applicable only to the class of forces where work done against the force gets ‘stored up’ as energy. When external constraints are removed, it manifests itself as kinetic energy. Mathematically, (for simplicity, in one dimension) the potential

**\*** *The variation of g with height is discussed in Chapter 8 on Gravitation*. energy *V*(*x*) is defined if the force *F*(*x*) can be written as

$$
F\left(x\right) = -\frac{\mathrm{d}V}{\mathrm{d}x}
$$

This implies that

$$
\int_{x_i}^{x_f} F(x)\mathrm{d}x = -\int_{V_i}^{V_f} \mathrm{d}V = V_i - V_f
$$

The work done by a conservative force such as gravity depends on the initial and final positions only. In the previous chapter we have worked on examples dealing with inclined planes. If an object of mass *m* is released from rest, from the top of a smooth (frictionless) inclined plane of height *h*, its speed at the bottom is √2*gh* irrespective of the angle of inclination. Thus, at the bottom of the inclined plane it acquires a kinetic energy, *mgh*. If the work done or the kinetic energy did depend on other factors such as the velocity or the particular path taken by the object, the force would be called non-conservative.

The dimensions of potential energy are [ML²T⁻²] and the unit is joule (J), the same as kinetic energy or work. To reiterate, the change in potential energy, for a conservative force, ∆*V* is equal to the negative of the work done by the force

$$
\Delta V = - F(x) \Delta x \tag{6.9}
$$

In the example of the falling ball considered in this section we saw how potential energy was converted to kinetic energy. This hints at an important principle of conservation in mechanics, which we now proceed to examine.

## 6.8 THE CONSERVATION OF MECHANICAL ENERGY

For simplicity we demonstrate this important principle for one-dimensional motion. Suppose that a body undergoes displacement ∆*x* under the action of a conservative force *F*. Then from the WE theorem we have,

$$
\Delta K = F(x) \, \Delta x
$$

If the force is conservative, the potential energy function *V*(*x*) can be defined such that

$$
- \Delta V = F(x) \Delta x
$$

The above equations imply that

$$
\Delta K + \Delta V = 0 \\ \Delta(K + V) = 0 \tag{6.10}
$$

which means that *K + V*, the sum of the kinetic and potential energies of the body is a constant. Over the whole path, *x<sub>i</sub>* to *x<sub>f</sub>*, this means that

$$
K_i + V(x_i) = K_f + V(x_f) \tag{6.11}
$$

The quantity *K* +*V*(*x*), is called the total mechanical energy of the system. Individually the kinetic energy *K* and the potential energy *V*(*x*) may vary from point to point, but the sum is a constant. The aptness of the term ‘conservative force’ is now clear.

Let us consider some of the definitions of a conservative force.

- A force *F*(*x*) is conservative if it can be derived from a scalar quantity *V*(*x*) by the relation given by Eq. (6.9). The three-dimensional generalisation requires the use of a vector derivative, which is outside the scope of this book.
- The work done by the conservative force depends only on the end points. This can be seen from the relation,
- *W = K<sub>f</sub>* – K*<sub>i</sub>* *= V* (*x<sub>i</sub>*) – *V*(*x<sub>f</sub>*)
- which depends on the end points.
- A third definition states that the work done by this force in a closed path is zero. This is once again apparent from Eq. (6.11) since *xi* = xf.

Thus, the principle of conservation of total mechanical energy can be stated as

**The total mechanical energy of a system is conserved if the forces, doing work on it, are conservative**.

The above discussion can be made more concrete by considering the example of the gravitational force once again and that of the spring force in the next section. Fig. 6.5 depicts a ball of mass *m* being dropped from a cliff of height *H*.

![Fig. 6.5 The conversion of potential energy to kinetic energy for a ball of mass m dropped from a height H.](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p121_fig01_06112026.png)

***Fig. 6.5*** *The conversion of potential energy to kinetic energy for a ball of mass m dropped from a height H*.

The total mechanical energies *E*₀, Eₕ, and E*<sub>H</sub>* of the ball at the indicated heights zero (ground level), *h* and *H*, are

$$
\begin{aligned} E_H &= mgH && (6.11\text{ a}) \\ E_h &= mgh + \frac{1}{2} m v_h^2 && (6.11\text{ b}) \\ E_0 &= (1/2)\, m v_f^2 && (6.11\text{ c}) \end{aligned}
$$
(6.11 a), (6.11 b), (6.11 c)

The constant force is a special case of a spatially dependent force *F*(*x*). Hence, the mechanical energy is conserved. Thus

$$
E_{H} = E_{0} \\ \text{or,} \quad mgH = \frac{1}{2} m v_{f}^{2} \\ v_{f} = \sqrt{2gH}
$$

a result that was obtained in section 3.7 for a freely falling body.

Further,

which implies,

$$
v_{\mathrm{h}}^{2} = 2g(H - h) \tag{6.11d}
$$

and is a familiar result from kinematics.

At the height *H*, the energy is purely potential. It is partially converted to kinetic at height *h* and is fully kinetic at ground level. This illustrates the conservation of mechanical energy.

***Example 6.7*** A bob of mass *m* is suspended by a light string of length *L* . It is imparted a horizontal velocity vₒ at the lowest point A such that it completes a semi-circular trajectory in the vertical plane with the string becoming slack only on reaching the topmost point, C. This is shown in Fig. 6.6. Obtain an expression for (i) vₒ; (ii) the speeds at points B and C; (iii) the ratio of the kinetic energies (*K<sub>B</sub>/K<sub>C</sub>*) at B and C. Comment on the nature of the trajectory of the bob after it reaches the point C.

![Fig. 6.6](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p122_fig01_06112026.png)

***Fig. 6.6***

***Answer*** (i) There are two external forces on the bob : gravity and the tension (*T* ) in the string. The latter does no work since the displacement of the bob is always normal to the string. The potential energy of the bob is thus associated with the gravitational force only. The total mechanical energy *E* of the system is conserved. We take the potential energy of the system to be zero at the lowest point *A*. Thus, at *A* :

$$
E = \frac{1}{2} m v_0^2 \\ T_A - mg = \frac{m v_0^2}{L} \text{ [Newton's Second Law]} \tag{6.12}
$$

where *T<sub>A</sub>* is the tension in the string at A. At the highest point C, the string slackens, as the tension in the string (*T<sub>C</sub>*) becomes zero.

Thus, at C

$$
E = \frac{1}{2} m v_c^2 + 2mgL \quad (6.13) \\ mg = \frac{m v_c^2}{L} \quad \text{[Newton's Second Law]} \quad (6.14)
$$
(6.13), (6.14)

where *v<sub>C</sub>* is the speed at C. From Eqs. (6.13) and (6.14)

$$
E = \frac{5}{2} mgL
$$

Equating this to the energy at A

$$
\frac{5}{2} mgL = \frac{m}{2} v_0^2 \\ \text{or,} \quad v_0 = \sqrt{5gL}
$$

(ii) It is clear from Eq. (6.14)

At B, the energy is

$$
E = \frac{1}{2} m v_B^2 + mgL
$$

Equating this to the energy at A and employing the result from (i), namely v₀² = 5gL ,

$$
\frac{1}{2} m v_B^2 + mgL = \frac{1}{2} m v_0^2 \\ = \frac{5}{2} m\, g\, L
$$

$$
\therefore v_B = \sqrt{3gL}
$$

(iii) The ratio of the kinetic energies at B and C is :

$$
\frac{K_B}{K_C} = \frac{\frac{1}{2} m v_B^2}{\frac{1}{2} m v_C^2} = \frac{3}{1}
$$

At point C, the string becomes slack and the velocity of the bob is horizontal and to the left. If the connecting string is cut at this instant, the bob will execute a projectile motion with horizontal projection akin to a rock kicked horizontally from the edge of a cliff. Otherwise the bob will continue on its circular path and complete the revolution.

## 6.9 THE POTENTIAL ENERGY OF A SPRING

The spring force is an example of a variable force which is conservative. Fig. 6.7 shows a block attached to a spring and resting on a smooth horizontal surface. The other end of the spring is attached to a rigid wall. The spring is light and may be treated as massless. In an ideal spring, the spring force Fₛ is proportional to *x* where *x* is the displacement of the block from the equilibrium position. The displacement could be either positive [Fig. 6.7(b)] or negative [Fig. 6.7(c)]. This force law for the spring is called Hooke’s law and is mathematically stated as

$$
F_s = - kx
$$

The constant *k* is called the spring constant. Its unit is N m⁻¹. The spring is said to be stiff if *k* is large and soft if *k* is small.

Suppose that we pull the block outwards as in Fig. 6.7(b). If the extension is xₘ, the work done by the spring force is

$$
W_s = \int_{0}^{x_m} F_s \, \mathrm{d}x = -\int_{0}^{x_m} kx \, \mathrm{d}x \\ = -\frac{k x_m^2}{2} \tag{6.15}
$$

This expression may also be obtained by considering the area of the triangle as in Fig. 6.7(d). Note that the work done by the external pulling force *F* is positive since it overcomes the spring force.

$$
W = +\frac{k x_m^2}{2} \tag{6.16}
$$

![Fig. 6.7 Illustration of the spring force with a block attached to the free end of the spring. (a) The spring force Fₛ is zero when the displacement x from the equilibrium position is zero. (b) For the stretched spring x > 0 and Fₛ < 0 (c) For the compressed spring x < 0 and Fₛ > 0.(d) The plot of Fₛ versus x. The area of the shaded triangle represents the work done by the spring force. Due to the opposing signs of Fₛ and x, this work done is negative, Wₛ = −kxₘ²/2.](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p123_fig01_06112026.png)

***Fig. 6.7*** *Illustration of the spring force with a block attached to the free end of the spring. (a) The spring force F*ₛ *is zero when the displacement x from the equilibrium position is zero. (b) For the stretched spring x > 0 and F*ₛ < 0 (c) For the compressed spring x < 0 and Fₛ *> 0.(d) The plot of F*ₛ *versus x. The area of the shaded triangle represents the work done by the spring force. Due to the opposing signs of F*ₛ *and x, this work done is negative, W*ₛ = −kxₘ²*/*2.

The same is true when the spring is compressed with a displacement *x<sub>c</sub>* (< 0). The spring force does work Wₛ = −kx*<sub>c</sub>*²/2 while the external force F does work + kxc² / *<sup>2</sup>*. If the block is moved from an initial displacement xᵢ to a final displacement *x<sub>f</sub>* , the work done by the spring force Wₛ is

$$
W_s = -\int_{x_i}^{x_f} k\, x \, \mathrm{d}x = \frac{k\, x_i^2}{2} - \frac{k\, x_f^2}{2} \tag{6.17}
$$

Thus the work done by the spring force depends only on the end points. Specifically, if the block is pulled from xᵢ and allowed to return to xᵢ ;

$$
W_s = -\int_{x_i}^{x_i} k\, x\, \mathrm{d}x = \frac{k x_i^2}{2} - \frac{k x_i^2}{2} \\ = 0 \tag{6.18}
$$

The work done by the spring force in a cyclic process is zero. We have explicitly demonstrated that the spring force (i) is position dependent only as first stated by Hooke, (Fₛ = − *kx*); (ii) does work which only depends on the initial and final positions, e.g. Eq. (6.17). Thus, the spring force is a **conservative force**.

We define the potential energy *V*(*x*) of the spring to be zero when block and spring system is in the equilibrium position. For an extension (or compression) *x* the above analysis suggests that

$$
V(x) = \frac{kx^2}{2} \tag{6.19}
$$

You may easily verify that − d*V/*d*x =* −*k x*, the spring force. If the block of mass *m* in Fig. 6.7 is extended to xₘ and released from rest, then its total mechanical energy at any arbitrary point *x*, where *x* lies between – xₘ and + xₘ, will be given by

$$
\frac{1}{2}k\,x_m^2 = \frac{1}{2}k\,x^2 + \frac{1}{2}m\,v^2
$$

where we have invoked the conservation of mechanical energy. This suggests that the speed and the kinetic energy will be maximum at the equilibrium position, *x =* 0, i.e.,

$$
\frac{1}{2} m v_m^2 = \frac{1}{2} k x_m^2
$$

where vₘ is the maximum speed.

$$
\text{or} \quad \upsilon_m = \sqrt{\frac{k}{m}}\, x_m
$$

Note that *k*/*m* has the dimensions of [T⁻²] and our equation is dimensionally correct. The kinetic energy gets converted to potential energy and vice versa, however, the total mechanical energy remains constant. This is graphically depicted in Fig. 6.8.

![Fig. 6.8 Parabolic plots of the potential energy V and kinetic energy K of a block attached to a spring obeying Hooke’s law. The two plots are complementary, one decreasing as the other increases. The total mechanical energy E = K + V remains constant.](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p124_fig01_06112026.png)

***Fig. 6.8*** *Parabolic plots of the potential energy V and kinetic energy K of a block attached to a spring obeying Hooke’s law. The two plots are complementary, one decreasing as the other increases. The total mechanical energy E = K + V remains constant*.

***Example 6.8*** To simulate car accidents, auto manufacturers study the collisions of moving cars with mounted springs of different spring constants. Consider a typical simulation with a car of mass 1000 kg moving with a speed 18.0 km/h on a smooth road and colliding with a horizontally mounted spring of spring constant 6.25 × 10³ N m⁻¹. What is the maximum compression of the spring ?

***Answer*** At maximum compression the kinetic energy of the car is converted entirely into the potential energy of the spring.

The kinetic energy of the moving car is

$$
K = \frac{1}{2} m v^{2} \\ = \frac{1}{2} \times 10^{3} \times 5 \times 5 \\ K = 1.25 \times 10^{4} \mathrm{~J}
$$

where we have converted 18 km h⁻¹ to 5 m s⁻¹ [It is useful to remember that 36 km h⁻¹ **= 10 m s**⁻¹]. At maximum compression xₘ, the potential energy *V* of the spring is equal to the kinetic energy *K* of the moving car from the principle of conservation of mechanical energy.

$$
V = \frac{1}{2} k \, x_m^2
$$

$$
= 1.25 \times 10^{4} \text{ J}
$$

We obtain

$$
x_m = 2.00 \text{ m}
$$

We note that we have idealised the situation. The spring is considered to be massless. The surface has been considered to possess negligible friction.

We conclude this section by making a few remarks on conservative forces.

- (i) Information on time is absent from the above discussions. In the example considered above, we can calculate the compression, but not the time over which the compression occurs. A solution of Newton’s Second Law for this system is required for temporal information.
- (ii) Not all forces are conservative. Friction, for example, is a non-conservative force. The principle of conservation of energy will have to be modified in this case. This is illustrated in Example 6.9.
- (iii) The zero of the potential energy is arbitrary. It is set according to convenience. For the spring force we took *V*(*x*) = 0, at *x* = 0, i.e. the unstretched spring had zero potential energy. For the constant gravitational force *mg*, we took *V =* 0 on the earth’s surface. In a later chapter we shall see that for the force due to the universal law of gravitation, the zero is best defined at an infinite distance from the gravitational source. However, once the zero of the potential energy is fixed in a given discussion, it must be consistently adhered to throughout the discussion. You cannot change horses in midstream !

***Example 6.9*** Consider Example 6.8 taking the coefficient of friction, µ, to be 0.5 and calculate the maximum compression of the spring.

***Answer*** In presence of friction, both the spring force and the frictional force act so as to oppose the compression of the spring as shown in Fig. 6.9.

We invoke the work-energy theorem, rather than the conservation of mechanical energy.

The change in kinetic energy is

![Fig. 6.9 The forces acting on the car.](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p125_fig01_06112026.png)

***Fig. 6.9*** *The forces acting on the car*.

$$
\Delta K = K_f - K_i = 0 - \frac{1}{2} m v^2
$$

The work done by the net force is

$$
W = -\frac{1}{2} k x_m^2 - \mu m g x_m
$$

Equating we have

$$
\frac{1}{2} m v^{2} = \frac{1}{2} k x_{m}^{2} + \mu m g x_{m}
$$

Now µ*mg* = 0.5 × 10³ × 10 = 5 × 10³ N (taking *g* =10.0 m s⁻²). After rearranging the above equation we obtain the following quadratic equation in the unknown xₘ.

$$
k x_{m}^{2} + 2\mu m g x_{m} - m v^{2} = 0
$$

$$
x_m = \frac{-\mu m g + \left[\mu^2 m^2 g^2 + m k v^2\right]^{1/2}}{k}
$$

where we take the positive square root since xₘ is positive. Putting in numerical values we obtain

$$
x_m = 1.35 \text{ m}
$$

which, as expected, is less than the result in Example 6.8.

If the two forces on the body consist of a conservative force *F<sub>c</sub>* and a non-conservative force *F<sub>nc</sub>* , the conservation of mechanical energy formula will have to be modified. By the WE theorem

$$
(F_c + F_{nc})\ \Delta x = \Delta K \\ \text{But} \quad F_c\ \Delta x = -\ \Delta V \\ \text{Hence,} \quad \Delta(K + V) = F_{nc} \Delta x \\ \Delta E = F_{nc} \Delta x
$$

where *E* is the total mechanical energy. Over the path this assumes the form

$$
E_f - E_i = W_{nc}
$$

where *W<sub>nc</sub>* is the total work done by the non-conservative forces over the path. Note that unlike the conservative force, *W<sub>nc</sub>* depends on the particular path *i* to *f*.

## 6.10 VARIOUS FORMS OF ENERGY : THE LAW OF CONSERVATION OF ENERGY

In the previous section we have discussed mechanical energy. We have seen that it can be classified into two distinct categories : one based on motion, namely kinetic energy; the other on configuration (position), namely potential energy. Energy comes in many a forms which transform into one another in ways which may not often be clear to us.

### 6.10.1 Heat

We have seen that the frictional force is not a conservative force. However, work is associated with the force of friction, Example 6.5. A block of mass *m* sliding on a rough horizontal surface with speed *v*₀ comes to a halt over a distance *x*₀. The work done by the force of kinetic friction *f* over *x*₀ is –*f x*₀. By the work-energy theorem m v₀²/2 = f x₀. If we confine our scope to mechanics, we would say that the kinetic energy of the block is ‘lost’ due to the frictional force. On examination of the block and the table we would detect a slight increase in their temperatures. The work done by friction is not ‘lost’, but is transferred as heat energy. This raises the internal energy of the block and the table. In winter, in order to feel warm, we generate heat by vigorously rubbing our palms together. We shall see later that the internal energy is associated with the ceaseless, often random, motion of molecules. A quantitative idea of the transfer of heat energy is obtained by noting that 1 kg of water releases about 42000 J of energy when it cools by10 °C.

### 6.10.2 Chemical Energy

One of the greatest technical achievements of humankind occurred when we discovered how to ignite and control fire. We learnt to rub two flint stones together (mechanical energy), got them to heat up and to ignite a heap of dry leaves (chemical energy), which then provided sustained warmth. A matchstick ignites into a bright flame when struck against a specially prepared chemical surface. The lighted matchstick, when applied to a firecracker, results in a spectacular display of sound and light.

Chemical energy arises from the fact that the molecules participating in the chemical reaction have different binding energies. A stable chemical compound has less energy than the separated parts. A chemical reaction is basically a rearrangement of atoms. If the total energy of the reactants is more than the products of the reaction, heat is released and the reaction is said to be an **exothermic** reaction. If the reverse is true, heat is absorbed and the reaction is **endothermic**. Coal consists of carbon and a kilogram of it when burnt releases about 3 × 10⁷ J of energy.

Chemical energy is associated with the forces that give rise to the stability of substances. These forces bind atoms into molecules, molecules into polymeric chains, etc. The chemical energy arising from the combustion of coal, cooking gas, wood and petroleum is indispensable to our daily existence.

### 6.10.3 Electrical Energy

The flow of electrical current causes bulbs to glow, fans to rotate and bells to ring. There are laws governing the attraction and repulsion of charges and currents, which we shall learn later. Energy is associated with an electric current. An urban Indian household consumes about 200 J of energy per second on an average.

### 6.10.4 The Equivalence of Mass and Energy

Till the end of the nineteenth century, physicists believed that in every physical and chemical process, the mass of an isolated system is conserved. Matter might change its phase, e.g. glacial ice could melt into a gushing stream, but matter is neither created nor destroyed; Albert Einstein (1879-1955) however, showed that mass and energy are equivalent and are related by the relation

$$
E = m\,c^{2} \tag{6.20}
$$

where *c*, the speed of light in vacuum is approximately 3 ×10⁸ m s⁻¹. Thus, a staggering amount of energy is associated with a mere kilogram of matter

$$
E = 1\times (3 \times 10^{8})^{2}\ \mathrm{J} = 9 \times 10^{16}\ \mathrm{J}.
$$

This is equivalent to the annual electrical output of a large (3000 MW) power generating station.

### 6.10.5 Nuclear Energy

The most destructive weapons made by man, the fission and fusion bombs are manifestations of the above equivalence of mass and energy [Eq. (6.20)]. On the other hand the explanation of the life-nourishing energy output of the sun is also based on the above equation. In this case effectively four light hydrogen nuclei fuse to form a helium nucleus whose mass is less than the sum of the masses of the reactants. This mass difference, called the mass defect ∆*m* is the source of energy (∆*m*)*c*². In fission, a heavy nucleus like uranium ²³⁵₉₂U, is split by a neutron into lighter nuclei. Once again the final mass is less than the initial mass and the mass difference translates into energy, which can be tapped to provide electrical energy as in nuclear power plants (controlled nuclear fission) or can be employed in making nuclear weapons (uncontrolled nuclear fission). Strictly, the energy ∆*E* released in a chemical reaction can also be related to the mass defect ∆*m =* ∆*E/c*². However, for a chemical reaction, this mass defect is much smaller than for a nuclear reaction. Table 6.3 lists the total energies for a variety of events and phenomena.

**Table 6.3 Approximate energy associated with various phenomena**

| Description | Energy (J) |
| --- | --- |
| Big Bang | 10⁶⁸ |
| Radio energy emitted by the galaxy during its lifetime | 10⁵⁵ |
| Rotational energy of the Milky Way | 10⁵² |
| Energy released in a supernova explosion | 10⁴⁴ |
| Ocean’s hydrogen in fusion | 10³⁴ |
| Rotational energy of the earth | 10²⁹ |
| Annual solar energy incident on the earth | 5×10²⁴ |
| Annual wind energy dissipated near earth’s surface | 10²² |
| Annual global energy usage by human | 3×10²⁰ |
| Annual energy dissipated by the tides | 10²⁰ |
| Energy release of 15-megaton fusion bomb | 10¹⁷ |
| Annual electrical output of large generating plant | 10¹⁶ |
| Thunderstorm | 10¹⁵ |
| Energy released in burning 1000 kg of coal | 3×10¹⁰ |
| Kinetic energy of a large jet aircraft | 10⁹ |
| Energy released in burning 1 litre of gasoline | 3×10⁷ |
| Daily food intake of a human adult | 10⁷ |
| Work done by a human heart per beat | 0.5 |
| Turning this page | 10⁻³ |
| Flea hop | 10⁻⁷ |
| Discharge of a single neuron | 10⁻¹⁰ |
| Typical energy of a proton in a nucleus | 10⁻¹³ |
| Typical energy of an electron in an atom | 10⁻¹⁸ |
| Energy to break one bond in DNA | 10⁻²⁰ |

***Example 6.10*** Examine Tables 6.1-6.3 and express (a) The energy required to break one bond in DNA in eV; (b) The kinetic energy of an air molecule (10⁻²¹ J) in eV; (c) The daily intake of a human adult in kilocalories.

***Answer*** (a) Energy required to break one bond of DNA is

$$
\frac{10^{-20}\,\mathrm{J}}{1.6\times10^{-19}\,\mathrm{J/eV}} \simeq 0.06\ \mathrm{eV}
$$

Note 0.1 eV = 100 meV (100 millielectron volt).

(b) The kinetic energy of an air molecule is

$$
\frac{10^{-21}\mathrm{J}}{1.6\times10^{-19}\mathrm{J/eV}} \simeq 0.0062 \mathrm{~eV}
$$

This is the same as 6.2 meV.

(c) The average human consumption in a day is

$$
\frac{10^{7}\,\mathrm{J}}{4.2 \times 10^{3}\ \mathrm{J/kcal}} \simeq 2400\ \mathrm{kcal}
$$

We point out a common misconception created by newspapers and magazines. They mention food values in calories and urge us to restrict diet intake to below 2400 calories. What they should be saying is kilocalories (kcal) and not calories. A person consuming 2400 calories a day will soon starve to death! 1 food calorie is 1 kcal.

### 6.10.6 The Principle of Conservation of Energy

We have seen that the total mechanical energy of the system is conserved if the forces doing work on it are conservative. If some of the forces involved are non-conservative, part of the mechanical energy may get transformed into other forms such as heat, light and sound. However, the total energy of an isolated system does not change, as long as one accounts for all forms of energy. Energy may be transformed from one form to another but the total energy of an isolated system remains constant. Energy can neither be created, nor destroyed.

Since the universe as a whole may be viewed as an isolated system, the total energy of the universe is constant. If one part of the universe loses energy, another part must gain an equal amount of energy.

The principle of conservation of energy cannot be proved. However, no violation of this principle has been observed. The concept of conservation and transformation of energy into various forms links together various branches of physics, chemistry and life sciences. It provides a unifying, enduring element in our scientific pursuits. From engineering point of view all electronic, communication and mechanical devices rely on some forms of energy transformation.

## 6.11 POWER

Often it is interesting to know not only the work done on an object, but also the rate at which this work is done. We say a person is physically fit if he not only climbs four floors of a building but climbs them fast. **Power** is defined as the time rate at which work is done or energy is transferred.

The average power of a force is defined as the ratio of the work, *W*, to the total time *t* taken

$$
P_{av} = \frac{W}{t}
$$

The instantaneous power is defined as the limiting value of the average power as time interval approaches zero,

$$
P = \frac{\mathrm{d}W}{\mathrm{d}t} \tag{6.21}
$$

The work *dW* done by a force F for a displacement *d***r** is d*W* = **F**.*d***r**. The instantaneous power can also be expressed as

$$
P = \mathbf{F} . \frac{\mathrm{d}\mathbf{r}}{\mathrm{d}t} \\ = \mathbf{F} . \mathbf{v} \tag{6.22}
$$

where **v** is the instantaneous velocity when the force is **F**.

Power, like work and energy, is a scalar quantity. Its dimensions are [ML²T⁻³]. In the SI, its unit is called a watt (W). The watt is 1 J s⁻¹. The unit of power is named after James Watt, one of the innovators of the steam engine in the eighteenth century.

There is another unit of power, namely the horse-power (hp)

$$
1 \text{ hp} = 746 \text{ W}
$$

This unit is still used to describe the output of automobiles, motorbikes, etc.

We encounter the unit watt when we buy electrical goods such as bulbs, heaters and refrigerators. A 100 watt bulb which is on for 10 hours uses 1 kilowatt hour (kWh) of energy.

$$
\begin{aligned} & 100\ (\text{watt}) \times 10\ (\text{hour}) \\ & = 1000 \text{ watt hour} \\ & =1 \text{ kilowatt hour (kWh)} \\ & = 10^{3}\ (\text{W}) \times 3600\ (\text{s}) \\ & = 3.6 \times 10^{6}\ \text{J} \end{aligned}
$$

Our electricity bills carry the energy consumption in units of kWh. Note that kWh is a unit of energy and not of power.

***Example 6.11*** An elevator can carry a maximum load of 1800 kg (elevator + passengers) is moving up with a constant speed of 2 m s⁻¹. The frictional force opposing the motion is 4000 N. Determine the minimum power delivered by the motor to the elevator in watts as well as in horse power.

***Answer*** The downward force on the elevator is

$$
F = m\,g + F_{f} = (1800 \times 10) + 4000 = 22000 \text{ N}
$$

The motor must supply enough power to balance this force. Hence,

$$
P = \mathbf{F} . \mathbf{v} = 22000 \times 2 = 44000 \text{ W} = 59 \text{ hp}
$$

## 6.12 COLLISIONS

In physics we study motion (change in position). At the same time, we try to discover physical quantities, which do not change in a physical process. The laws of momentum and energy conservation are typical examples. In this section we shall apply these laws to a commonly encountered phenomena, namely collisions. Several games such as billiards, marbles or carrom involve collisions. We shall study the collision of two masses in an idealised form.

Consider two masses *m*₁ and *m*₂. The particle *m*₁ is moving with speed *v*₁ᵢ , the subscript ‘*i*’ implying initial. We can cosider *m*₂ to be at rest. No loss of generality is involved in making such a selection. In this situation the mass *m*₁ collides with the stationary mass *m*₂ and this is depicted in Fig. 6.10.

![Fig. 6.10 also depicts the collision of a moving mass m₁ with the stationary mass m₂. Linear momentum is conserved in such a collision. Since momentum is a vector this implies three equations for the three directions {x, y, z}. Consider the plane determined by the final velocity directions of m₁ and m₂ and choose it to be the x-y plane. The conservation of the z-component of the linear momentum implies that the entire collision is in the x-y plane. The x- and y-component equations are](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/018_vec01_06112026.png)

**Fig. 6.10** also depicts the collision of a moving mass *m*₁ with the stationary mass *m*₂. Linear momentum is conserved in such a collision. Since momentum is a vector this implies three equations for the three directions {*x, y, z*}. Consider the plane determined by the final velocity directions of *m*₁ and *m*₂ and choose it to be the *x-y* plane. The conservation of the *z*-component of the linear momentum implies that the entire collision is in the *x-y* plane. The *x*- and *y-*component equations are

![Fig. 6.10 Collision of mass m₁, with a stationary mass m₂.](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p129_fig01_06112026.png)

***Fig. 6.10*** *Collision of mass m*₁, *with a stationary mass m*₂.

The masses *m*₁ and *m*₂ fly-off in different directions. We shall see that there are relationships, which connect the masses, the velocities and the angles.

### 6.12.1 Elastic and Inelastic Collisions

In all collisions the total linear momentum is conserved; the initial momentum of the system is equal to the final momentum of the system. One can argue this as follows. When two objects collide, the mutual impulsive forces acting over the collision time ∆*t* cause a change in their respective momenta :

$$
\begin{aligned} \Delta \mathbf{p}_1 &= \mathbf{F}_{12} \, \Delta t \\ \Delta \mathbf{p}_2 &= \mathbf{F}_{21} \, \Delta t \end{aligned}
$$

where **F**₁₂ is the force exerted on the first particle by the second particle. **F**₂₁ is likewise the force exerted on the second particle by the first particle. Now from Newton’s third law, **F**₁₂ = − **F**₂₁. This implies

$$
\Delta \mathbf{p}_1 + \Delta \mathbf{p}_2 = \mathbf{0}
$$

The above conclusion is true even though the forces vary in a complex fashion during the collision time ∆*t*. Since the third law is true at every instant, the total impulse on the first object is equal and opposite to that on the second.

On the other hand, the total kinetic energy of the system is not necessarily conserved. The impact and deformation during collision may generate heat and sound. Part of the initial kinetic energy is transformed into other forms of energy. A useful way to visualise the deformation during collision is in terms of a ‘compressed spring’. If the ‘spring’ connecting the two masses regains its original shape without loss in energy, then the initial kinetic energy is equal to the final kinetic energy but the kinetic energy during the collision time ∆*t* is not constant. Such a collision is called an **elastic collision**. On the other hand the deformation may not be relieved and the two bodies could move together after the collision. A collision in which the two particles move together after the collision is called a **completely inelastic collision**. The intermediate case where the deformation is partly relieved and some of the initial kinetic energy is lost is more common and is appropriately called an **inelastic collision**.

### 6.12.2 Collisions in One Dimension

Consider first a **completely inelastic collision** in one dimension. Then, in Fig. 6.10,

$$
\theta_1 = \theta_2 = 0 \\ m_1 \upsilon_{1i} = (m_1 + m_2) \upsilon_f \quad \text{(momentum conservation)} \\ \upsilon_f = \frac{m_1}{m_1 + m_2} \upsilon_{1i} \tag{6.23}
$$

The loss in kinetic energy on collision is

$$
\Delta K = \frac{1}{2} m_1 v_{1i}^2 - \frac{1}{2} (m_1 + m_2) v_f^2 \\ = \frac{1}{2} m_1 v_{1i}^2 - \frac{1}{2} \frac{m_1^2}{m_1 + m_2} v_{1i}^2 \quad \text{[using Eq. (6.23)]} \\ = \frac{1}{2} m_1 v_{1i}^2 \left[ 1 - \frac{m_1}{m_1 + m_2} \right]
$$

**An experiment on head-on collision** In performing an experiment on collision on a horizontal surface, we face three difficulties. One, there will be friction and bodies will not travel with uniform velocities. Two, if two bodies of different sizes collide on a table, it would be difficult to arrange them for a head-on collision unless their centres of mass are at the same height above the surface. Three, it will be fairly difficult to measure velocities of the two bodies just before and just after collision. By performing this experiment in a vertical direction, all the three difficulties vanish. Take two balls, one of which is heavier (basketball/football/volleyball) and the other lighter (tennis ball/rubber ball/table tennis ball). First take only the heavier ball and drop it vertically from some height, say 1 m. Note to which it rises. This gives the velocities near the floor or ground, just before and just after the bounce (by using v² = 2gh). Hence you will get the coefficient of restitution. Now take the big ball and a small ball and hold them in your hands one over the other, with the heavier ball below the lighter one, as shown here. Drop them together, taking care that they remain together while falling, and see what happens. You will find that the heavier ball rises less than when it was dropped alone, while the lighter one shoots up to about 3 m. With practice, you will be able to hold the ball properly so that the lighter ball rises vertically up and does not fly sideways. This is head-on collision. You can try to find the best combination of balls which gives you the best effect. You can measure the masses on a standard balance. We leave it to you to think how you can determine the initial and final velocities of the balls.

$$
= \frac{1}{2} \frac{m_1 m_2}{m_1 + m_2} v_{1i}^2
$$

which is a positive quantity as expected.

Consider next an elastic collision. Using the above nomenclature with θ₁ *=* θ₂ *=* 0, the momentum and kinetic energy conservation equations are

$$
m_1 \upsilon_{1i} = m_1 \upsilon_{1f} + m_2 \upsilon_{2f} \tag{6.24}
$$

$$
m_1 v_{1i}^2 = m_1 v_{1f}^2 + m_2 v_{2f}^2 \tag{6.25}
$$

From Eqs. (6.24) and (6.25) it follows that,

$$
m_1 v_{1i} (v_{2f} - v_{1i}) = m_1 v_{1f} (v_{2f} - v_{1f}) \\ \text{or,} \quad v_{2f} (v_{1i} - v_{1f}) = v_{1i}^2 - v_{1f}^2 \\ = (v_{1i} - v_{1f})(v_{1i} + v_{1f})
$$

$$
\text{Hence,} \qquad \therefore v_{2f} = v_{1i} + v_{1f} \tag{6.26}
$$

Substituting this in Eq. (6.24), we obtain

![](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p130_fig01_06112026.png)

$$
v_{1f} = \frac{(m_1 - m_2)}{m_1 + m_2} v_{1i} \qquad (6.27) \\ \text{and} \quad v_{2f} = \frac{2m_1 v_{1i}}{m_1 + m_2} \qquad (6.28)
$$
(6.27), (6.28)

Thus, the ‘unknowns’ {*v*₁*<sub>f</sub>*, *v*₂f} are obtained in terms of the ‘knowns’ {*m*₁, *m*₂, *v*₁*<sub>i</sub>*}. Special cases of our analysis are interesting.

**Case I** : If the two masses are equal

$$
v_{1f} = 0 \\ v_{2f} = v_{1i}
$$

The first mass comes to rest and pushes off the second mass with its initial speed on collision.

**Case II** : If one mass dominates, e.g. *m*₂ > > *m*₁

$$
v_{1f} \simeq - v_{1i} \qquad v_{2f} \simeq 0
$$

The heavier mass is undisturbed while the lighter mass reverses its velocity.

***Example 6.12*** **Slowing down of neutrons**: In a nuclear reactor a neutron of high speed (typically 10⁷ m s⁻¹) must be slowed to 10³ m s⁻¹ so that it can have a high probability of interacting with isotope ²³⁵₉₂U and causing it to fission. Show that a neutron can lose most of its kinetic energy in an elastic collision with a light nuclei like deuterium or carbon which has a mass of only a few times the neutron mass. The material making up the light nuclei, usually heavy water (D₂O) or graphite, is called a moderator.

***Answer*** The initial kinetic energy of the neutron is

$$
K_{1i} = \frac{1}{2} m_1 v_{1i}^2
$$

while its final kinetic energy from Eq. (6.27)

$$
K_{1f} = \frac{1}{2} m_1 v_{1f}^2 = \frac{1}{2} m_1 \left( \frac{m_1 - m_2}{m_1 + m_2} \right)^2 v_{1i}^2
$$

The fractional kinetic energy lost is

$$
f_1 = \frac{K_{1f}}{K_{1i}} = \left( \frac{m_1 - m_2}{m_1 + m_2} \right)^2
$$

while the fractional kinetic energy gained by the moderating nuclei $*K<sub>2f</sub>*/K<sub>1i</sub>$ is

$$
f_2 = 1 - f_1 \text{ (elastic collision)} \\ = \frac{4m_1 m_2}{\left(m_1 + m_2\right)^2}
$$

One can also verify this result by substituting from Eq. (6.28).

For deuterium *m*₂ *=* 2*m*₁ and we obtain *f*₁ *=* 1/9 while *f*₂ *=* 8/9. Almost 90% of the neutron’s energy is transferred to deuterium. For carbon *f*₁ *=* 71.6% and *f*₂ *=* 28.4%. In practice, however, this number is smaller since head-on collisions are rare.

If the initial velocities and final velocities of both the bodies are along the same straight line, then it is called a one-dimensional collision, or **head-on collision**. In the case of small spherical bodies, this is possible if the direction of travel of body 1 passes through the centre of body 2 which is at rest. In general, the collision is two-dimensional, where the initial velocities and the final velocities lie in a plane.

### 6.12.3 Collisions in Two Dimensions

$$
m_1 v_{1i} = m_1 v_{1f} \cos \theta_1 + m_2 v_{2f} \cos \theta_2 \\ 0 = m_1 v_{1f} \sin \theta_1 - m_2 v_{2f} \sin \theta_2
$$
(6.29), (6.30)

One knows {*m*₁, m₂, v₁ᵢ} in most situations. There are thus four unknowns {$v<sub>1f</sub>$, $v<sub>2</sub>*<sub>f</sub>*$, θ₁ *and* θ₂}, and only two equations. If θ₁ *=* θ₂ *=* 0, we regain Eq. (6.24) for one dimensional collision.

If, further the collision is elastic,

$$
\frac{1}{2}m_1 v_{1i}^{2} = \frac{1}{2}m_1 v_{1f}^{2} + \frac{1}{2}m_2 v_{2f}^{2} \tag{6.31}
$$

We obtain an additional equation. That still leaves us one equation short. At least one of the four unknowns, say θ₁, must be made known for the problem to be solvable. For example, θ₁ can be determined by moving a detector in an angular fashion from the x to the y axis. Given {m₁, m₂, v₁ᵢ, θ₁} we can determine {$v<sub>1f</sub>$, $v<sub>2f</sub>$, θ₂} fro*m* Eqs. (6.29)-(6.31).

***Example 6.13*** Consider the collision depicted in Fig. 6.10 to be between two billiard balls with equal masses *m*₁ *= m*₂. The first ball is called the cue while the second ball is called the target. The billiard player wants to ‘sink’ the target ball in a corner pocket, which is at an angle θ₂ *=* 37°. Assume that the collision is elastic and that friction and rotational motion are not important. Obtain θ₁.

***Answer*** From momentum conservation, since the masses are equal

$$
\mathbf{v}_{1i} = \mathbf{v}_{1f} + \mathbf{v}_{2f} \\ \text{or} \quad v_{1i}^{2} = \left(\mathbf{v}_{1f} + \mathbf{v}_{2f}\right) \cdot \left(\mathbf{v}_{1f} + \mathbf{v}_{2f}\right) \\ = v_{1f}^{2} + v_{2f}^{2} + 2\mathbf{v}_{1f}.\mathbf{v}_{2f}
$$

$$
= \left\{ v_{1f}{}^{2} + v_{2f}{}^{2} + 2v_{1f}v_{2f} \cos \left( \theta_{1} + 37^{\circ} \right) \right\} \tag{6.32}
$$

Since the collision is elastic and *m*₁ *= m*₂ it follows from conservation of kinetic energy that

$$
{v_{1i}}^2 = {v_{1f}}^2 + {v_{2f}}^2 \tag{6.33}
$$

Comparing Eqs. (6.32) and (6.33), we get

$$
\cos (\theta_1 + 37^\circ) = 0 \\ \text{or} \quad \theta_1 + 37^\circ = 90^\circ \\ \text{Thus,} \quad \theta_1 = 53^\circ
$$

This proves the following result : when two equal masses undergo a glancing elastic collision with one of them at rest, after the collision, they will move at right angles to each other.

The matter simplifies greatly if we consider spherical masses with smooth surfaces, and assume that collision takes place only when the bodies touch each other. This is what happens in the games of marbles, carrom and billiards.

In our everyday world, collisions take place only when two bodies touch each other. But consider a comet coming from far distances to the sun, or alpha particle coming towards a nucleus and going away in some direction. Here we have to deal with forces involving action at a distance. Such an event is called scattering. The velocities and directions in which the two particles go away depend on their initial velocities as well as the type of interaction between them, their masses, shapes and sizes.

   **SUMMARY**
1. The *work-energy theorem* states that the change in kinetic energy of a body is the work done by the net force on the body.

$$
K_f - K_i = W_{net}
$$

2. A force is *conservative* if (i) work done by it on an object is path independent and depends only on the end points {xᵢ, xⱼ}, or (ii) the work done by the force is zero for an arbitrary closed path taken by the object such that it returns to its initial position. 3. For a conservative force in one dimension, we may define a *potential energy* function *V*(*x*) such that

$$
F(x) = -\frac{\mathrm{d}V(x)}{\mathrm{d}x}
$$

$$
V_i - V_f = \int_{x_i}^{x_f} F\left(x\right) \mathrm{d}x
$$

4. The principle of conservation of mechanical energy states that the total mechanical energy of a body remains constant if the only forces that act on the body are conservative.
5. The *gravitational potential energy* of a particle of mass *m* at a height *x* about the earth’s surface is *V*(*x*) *= m g x* where the variation of g with height is ignored.
6. The elastic potential energy of a spring of force constant *k* and extension *x* is

$$
V(x) = \frac{1}{2} k x^{2}
$$

7. The scalar or dot product of two vectors **A** and **B** is written as **A.B** and is a scalar quantity given by : A·B = *AB* cos θ, where θ is the angle between **A** and **B**. It can be positive, negative or zero depending upon the value of θ. The scalar product of two vectors can be interpreted as the product of magnitude of one vector and component of the other vector along the first vector. For unit vectors :

$$
\hat{\mathbf{i}} \cdot \hat{\mathbf{i}} = \hat{\mathbf{j}} \cdot \hat{\mathbf{j}} = \hat{\mathbf{k}} \cdot \hat{\mathbf{k}} = 1 \text{ and } \hat{\mathbf{i}} \cdot \hat{\mathbf{j}} = \hat{\mathbf{j}} \cdot \hat{\mathbf{k}} = \hat{\mathbf{k}} \cdot \hat{\mathbf{i}} = 0
$$

Scalar products obey the commutative and the distributive laws.

| Physical Quantity | Symbol | Dimensions | Units | Remarks |
| --- | --- | --- | --- | --- |
| Work | $W$ | $[\mathrm{ML}^{2}\mathrm{T}^{-2}]$ | J | $\mathrm{W} = \mathbf{F.d}$ |
| Kinetic energy | $K$ | $[\mathrm{ML}^{2}\mathrm{T}^{-2}]$ | J | $K = \frac{1}{2} m v^{2}$ |
| Potential energy | $V(x)$ | $[\mathrm{ML}^{2}\mathrm{T}^{-2}]$ | J | $F(x) = -\frac{\mathrm{d}V(x)}{\mathrm{d}x}$ |
| Mechanical energy | $E$ | $[\mathrm{ML}^{2}\mathrm{T}^{-2}]$ | J | $E = K + V$ |
| Spring constant | $k$ | $[\mathrm{MT}^{-2}]$ | $\mathrm{N\ m}^{-1}$ | $F = - kx$ $V(x) = \frac{1}{2} kx^{2}$ |
| Power | $P$ | $[\mathrm{ML}^{2}\mathrm{T}^{-3}]$ | W | $\mathrm{P} = \mathbf{F.v}$ $\mathrm{P} = \frac{\mathrm{d}W}{\mathrm{d}t}$ |

**POINTS TO PONDER** 1. The phrase ‘calculate the work done’ is incomplete. We should refer (or imply clearly by context) to the work done by a specific force or a group of forces on a given body over a certain displacement. 2. Work done is a scalar quantity. It can be positive or negative unlike mass and kinetic energy which are positive scalar quantities. The work done by the friction or viscous force on a moving body is negative. 3. For two bodies, the sum of the mutual forces exerted between them is zero from Newton’s Third Law, F₁₂ + F₂₁ = 0 But the sum of the work done by the two forces need not *always cancel, i.e*. W₁₂ + W₂₁ ≠ 0 However, it *may sometimes be true*. 4. The work done by a force can be calculated sometimes even if the exact nature of the force is not known. This is clear from Example 6.2 where the WE theorem is used in such a situation. 5. The WE theorem is not independent of Newton’s Second Law. The WE theorem may be viewed as a scalar form of the Second Law. The principle of conservation of mechanical energy may be viewed as a consequence of the WE theorem for conservative forces. 6. The WE theorem holds in all inertial frames. It can also be extended to non-inertial frames provided we include the pseudoforces in the calculation of the net force acting on the body under consideration. 7. The potential energy of a body subjected to a conservative force is always undetermined upto a constant. For example, the point where the potential energy is zero is a matter of choice. For the gravitational potential energy *m*g*h*, the zero of the potential energy is chosen to be the ground. For the spring potential energy *kx*²*/*2 , the zero of the potential energy is the equilibrium position of the oscillating mass. 8. Every force encountered in mechanics does not have an associated potential energy. For example, work done by friction over a closed path is not zero and no potential energy can be associated with friction. 9. During a collision : (a) the total linear momentum is conserved at each instant of the collision ; (b) the kinetic energy conservation (even if the collision is elastic) applies after the collision is over and does not hold at every instant of the collision. In fact the two colliding objects are deformed and may be momentarily at rest with respect to each other.

## Exercises

**6.1** The sign of work done by a force on a body is important to understand. State carefully if the following quantities are positive or negative:

   (a) work done by a man in lifting a bucket out of a well by means of a rope tied to the bucket.

   (b) work done by gravitational force in the above case,

   (c) work done by friction on a body sliding down an inclined plane,

   (d) work done by an applied force on a body moving on a rough horizontal plane with uniform velocity,

   (e) work done by the resistive force of air on a vibrating pendulum in bringing it to rest.

![Fig. 6.11](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p134_fig01_06112026.png)

***Fig. 6.11***

**6.2** A body of mass 2 kg initially at rest moves under the action of an applied horizontal force of 7 N on a table with coefficient of kinetic friction = 0.1. Compute the

   (a) work done by the applied force in 10 s,

   (b) work done by friction in 10 s,

   (c) work done by the net force on the body in 10 s,

   (d) change in kinetic energy of the body in 10 s, and interpret your results.

**6.3** Given in Fig. 6.11 are examples of some potential energy functions in one dimension. The total energy of the particle is indicated by a cross on the ordinate axis. In each case, specify the regions, if any, in which the particle cannot be found for the given energy. Also, indicate the minimum total energy the particle must have in each case. Think of simple physical contexts for which these potential energy shapes are relevant.

![Fig. 6.12](https://d30lmobgrc5gb8.cloudfront.net/general/12112026/ncert/2022-23/PHY11O/ch06/p135_fig01-a2f14ad8_12112026.png)

***Fig. 6.12***

**6.4** The potential energy function for a particle executing linear simple harmonic motion is given by *V*(*x*) *= kx*²*/*2, where *k* is the force constant of the oscillator. For *k =* 0.5 N m⁻¹, the graph of *V*(*x*) versus *x* is shown in Fig. 6.12. Show that a particle of total energy 1 J moving under this potential must ‘turn back’ when it reaches *x* = ± 2 m.

**6.5** Answer the following :

   (a) The casing of a rocket in flight burns up due to friction. At whose expense is the heat energy required for burning obtained? The rocket or the atmosphere?

   (b) Comets move around the sun in highly elliptical orbits. The gravitational force on the comet due to the sun is not normal to the comet’s velocity in general. Yet the work done by the gravitational force over every complete orbit of the comet is zero. Why ?

   (c) An artificial satellite orbiting the earth in very thin atmosphere loses its energy gradually due to dissipation against atmospheric resistance, however small. Why then does its speed increase progressively as it comes closer and closer to the earth ?

   (d) In Fig. 6.13 (i) the man walks 2 m carrying a mass of 15 kg on his hands. In Fig. 6.13 (ii) , he walks the same distance pulling the rope behind him. The rope goes over a pulley, and a mass of 15 kg hangs at its other end. In which case is the work done greater ?

![Fig. 6.13](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p135_fig02_06112026.png)

***Fig. 6.13***

**6.6** Underline the correct alternative :

   (a) When a conservative force does positive work on a body, the potential energy of the body increases/decreases/remains unaltered.

   (b) Work done by a body against friction always results in a loss of its kinetic/potential energy.

   (c) The rate of change of total momentum of a many-particle system is proportional to the external force/sum of the internal forces on the system.

   (d) In an inelastic collision of two bodies, the quantities which do not change after the collision are the total kinetic energy/total linear momentum/total energy of the system of two bodies.

**6.7** State if each of the following statements is true or false. Give reasons for your answer.

   (a) In an elastic collision of two bodies, the momentum and energy of each body is conserved.

   (b) Total energy of a system is always conserved, no matter what internal and external forces on the body are present.

   (c) Work done in the motion of a body over a closed loop is zero for every force in nature.

   (d) In an inelastic collision, the final kinetic energy is always less than the initial kinetic energy of the system.

**6.8** Answer carefully, with reasons :

   (a) In an elastic collision of two billiard balls, is the total kinetic energy conserved during the short time of collision of the balls (i.e. when they are in contact) ?

   (b) Is the total linear momentum conserved during the short time of an elastic collision of two balls ?

   (c) What are the answers to (a) and (b) for an inelastic collision ?

   (d) If the potential energy of two billiard balls depends only on the separation distance between their centres, is the collision elastic or inelastic ? (Note, we are talking here of potential energy corresponding to the force during collision, not gravitational potential energy).

**6.9** A body is initially at rest. It undergoes one-dimensional motion with constant acceleration. The power delivered to it at time t is proportional to

   (i) t¹ᐟ²

   (ii) t

   (iii) t³ᐟ²

   (iv) t²

**6.10** A body is moving unidirectionally under the influence of a source of constant power. Its displacement in time t is proportional to

   (i) t¹ᐟ²

   (ii) t

   (iii) t³ᐟ²

   (iv) t²

**6.11** A body constrained to move along the z-axis of a coordinate system is subject to a constant force **F** given by

   $F = -\hat{i} + 2 \hat{j} + 3 \hat{k} N$

   where î, ĵ, **k**̂ are unit vectors along the *x*-, *y*- and *z*-axis of the system respectively. What is the work done by this force in moving the body a distance of 4 m along the *z*-axis ?

**6.12** An electron and a proton are detected in a cosmic ray experiment, the first with kinetic energy 10 keV, and the second with 100 keV. Which is faster, the electron or the proton ? Obtain the ratio of their speeds. (electron mass = 9.11×10⁻³¹ kg, proton mass = 1.67×10⁻²⁷ kg, 1 eV = 1.60 ×10⁻¹⁹ J).

**6.13** A rain drop of radius 2 mm falls from a height of 500 m above the ground. It falls with decreasing acceleration (due to viscous resistance of the air) until at half its original height, it attains its maximum (terminal) speed, and moves with uniform speed thereafter. What is the work done by the gravitational force on the drop in the first and second half of its journey ? What is the work done by the resistive force in the entire journey if its speed on reaching the ground is 10 m s⁻¹ ?

**6.14** A molecule in a gas container hits a horizontal wall with speed 200 m s⁻¹ and angle 30° with the normal, and rebounds with the same speed. Is momentum conserved in the collision ? Is the collision elastic or inelastic ?

**6.15** A pump on the ground floor of a building can pump up water to fill a tank of volume 30 m³ in 15 min. If the tank is 40 m above the ground, and the efficiency of the pump is 30%, how much electric power is consumed by the pump ?

**6.16** Two identical ball bearings in contact with each other and resting on a frictionless table are hit head-on by another ball bearing of the same mass moving initially with a speed *V*. If the collision is elastic, which of the following (Fig. 6.14) is a possible result after collision ?

![Fig. 6.14](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p136_fig01_06112026.png)

***Fig. 6.14***

**6.17** The bob A of a pendulum released from 30° to the vertical hits another bob B of the same mass at rest on a table as shown in Fig. 6.15. How high does the bob A rise after the collision ? Neglect the size of the bobs and assume the collision to be elastic.

![Fig. 6.15](https://d30lmobgrc5gb8.cloudfront.net/general/12112026/ncert/2022-23/PHY11O/ch06/p137_fig01-1057a9df_12112026.png)

***Fig. 6.15***

**6.18** The bob of a pendulum is released from a horizontal position. If the length of the pendulum is 1.5 m, what is the speed with which the bob arrives at the lowermost point, given that it dissipated 5% of its initial energy against air resistance ?

**6.19** A trolley of mass 300 kg carrying a sandbag of 25 kg is moving uniformly with a speed of 27 km/h on a frictionless track. After a while, sand starts leaking out of a hole on the floor of the trolley at the rate of 0.05 kg s⁻¹. What is the speed of the trolley after the entire sand bag is empty ?

**6.20** A body of mass 0.5 kg travels in a straight line with velocity *v* =*a x*³/² where *a =* 5 m⁻¹/² s⁻¹. What is the work done by the net force during its displacement from *x* = 0 to *x* = 2 m ?

**6.21** The blades of a windmill sweep out a circle of area A.

   (a) If the wind flows at a velocity v perpendicular to the circle, what is the mass of the air passing through it in time t ?

   (b) What is the kinetic energy of the air ?

   (c) Assume that the windmill converts 25% of the wind’s energy into electrical energy, and that A = 30 m², v = 36 km/h and the density of air is 1.2 kg m⁻³. What is the electrical power produced ?

**6.22** A person trying to lose weight (dieter) lifts a 10 kg mass, one thousand times, to a height of 0.5 m each time. Assume that the potential energy lost each time she lowers the mass is dissipated.

   (a) How much work does she do against the gravitational force ?

   (b) Fat supplies 3.8 × 10⁷J of energy per kilogram which is converted to mechanical energy with a 20% efficiency rate. How much fat will the dieter use up?

**6.23** A family uses 8 kW of power.

   (a) Direct solar energy is incident on the horizontal surface at an average rate of 200 W per square meter. If 20% of this energy can be converted to useful electrical energy, how large an area is needed to supply 8 kW?

   (b) Compare this area to that of the roof of a typical house.

### Additional Exercises

**6.24** A bullet of mass 0.012 kg and horizontal speed 70 m s⁻¹ strikes a block of wood of mass 0.4 kg and instantly comes to rest with respect to the block. The block is suspended from the ceiling by means of thin wires. Calculate the height to which the block rises. Also, estimate the amount of heat produced in the block.

**6.25** Two inclined frictionless tracks, one gradual and the other steep meet at A from where two stones are allowed to slide down from rest, one on eac*h* track (Fig. 6.16). Will the stones reach the bottom at the same time? Will they reach there with the same speed? Explain. Given θ₁ = 30°, θ₂ = 60°, and h = 10 m, what are the speeds and times taken by the two stones ?

![Fig. 6.16](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p137_fig02_06112026.png)

***Fig. 6.16***

**6.26** A 1 kg block situated on a rough incline is connected to a spring of spring constant 100 N m⁻¹ as shown in Fig. 6.17. The block is released from rest with the spring in the unstretched position. The block moves 10 cm down the incline before coming to rest. Find the coefficient of friction between the block and the incline. Assume that the spring has a negligible mass and the pulley is frictionless.

![Fig. 6.17](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p138_fig01_06112026.png)

***Fig. 6.17***

**6.27** A bolt of mass 0.3 kg falls from the ceiling of an elevator moving down with an uniform speed of 7 m s⁻¹. It hits the floor of the elevator (length of the elevator = 3 m) and does not rebound. What is the heat produced by the impact ? Would your answer be different if the elevator were stationary ?

**6.28** A trolley of mass 200 kg moves with a uniform speed of 36 km/h on a frictionless track. A child of mass 20 kg runs on the trolley from one end to the other (10 m away) with a speed of 4 m s⁻¹ relative to the trolley in a direction opposite to the its motion, and jumps out of the trolley. What is the final speed of the trolley ? How much has the trolley moved from the time the child begins to run ?

**6.29** Which of the following potential energy curves in Fig. 6.18 cannot possibly describe the elastic collision of two billiard balls ? Here *r* is the distance between centres of the balls.

![Fig. 6.18](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p138_fig02_06112026.png)

***Fig. 6.18***

**6.30** Consider the decay of a free neutron at rest : *n* → *p + e*⁻

- Show that the two-body decay of this type must necessarily give an electron of fixed energy and, therefore, cannot account for the observed continuous energy distribution in the β-decay of a neutron or a nucleus (Fig. 6.19).

![Fig. 6.19](https://d30lmobgrc5gb8.cloudfront.net/general/14112026/ncert/2022-23/PHY11O/ch06/p139_fig01-1ac454f5_14112026.png)

***Fig. 6.19***

[Note: The simple result of this exercise was one among the several arguments advanced by W. Pauli to predict the existence of a third particle in the decay products of β-decay. This particle is known as neutrino. We now know that it is a particle of intrinsic spin ½ (like *e*⁻, *p* or *n*), but is neutral, and either massless or having an extremely small mass (compared to the mass of electron) and which interacts very weakly with matter. The correct decay process of neutron is : *n* → *p + e*⁻ + ν ]

### APPENDIX 6.1 : POWER CONSUMPTION IN WALKING

The table below lists the approximate power expended by an adult human of mass 60 kg.

![Table 6.4 Approximate power consumption](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p140_table01_06112026.png)

**Table 6.4** Approximate power consumption

| Activity | Power (W) |
| --- | --- |
| Sleeping | 75 |
| Slow Walking | 200 |
| Bicycling | 500 |
| Heart beat | 1.2 |

Consider a person walking with constant speed *v*₀. The mechanical work he does may be estimated simply with the help of the work-energy theorem. Assume :

- (a) The major work done in walking is due to the acceleration and deceleration of the legs with each stride (See Fig. 6.20).
- (b) Neglect air resistance.
- (c) Neglect the small work done in lifting the legs against gravity.
- (d) Neglect the swinging of hands etc. as is common in walking.

As we can see in Fig. 6.20, in each stride the leg is brought from rest to a speed, approximately equal to the speed of walking, and then brought to rest again.

![Fig. 6.20 An illustration of a single stride in walking. While the first leg is maximally off the round, the second leg is on the ground and vice-versa](https://d30lmobgrc5gb8.cloudfront.net/general/06112026/ncert/2022-23/PHY11O/ch06/p140_fig03_06112026.png)

***Fig. 6.20*** *An illustration of a single stride in walking. While the first leg is maximally off the round, the second leg is on the ground and vice-versa*

The work done by one leg in each stride is mₗ v₀² by the work-energy theore*m*. Here mₗ is the mass of the leg. Note mₗ *v*₀²/2 energy is expended by one set of leg muscles to bring the foot fro*m* rest to speed *v*₀ while an additional mₗ *v*₀²/2 is expended by a complementary set of leg muscles to bring the foot to rest fro*m* speed *v*₀. Hence work done by both legs in one stride is (study Fig. 6.20 carefully)

$$
W_s = 2 m_l v_0^2 \tag{6.34}
$$

Assuming mass of the leg mₗ= 10 kg and slow running with a speed of 10 k*m* in a hour which translates to approximately 3 m s⁻¹, we obtain

$$
W_{s} = 180 \text{ J / stride}
$$

If we take a stride to be 2 m long, the person covers 1.5 strides per second at his speed of 3 m s⁻¹. Thus the power expended

$$
P = 180 \frac{\mathrm{J}}{\mathrm{stride}} \times 1.5 \frac{\mathrm{stride}}{\mathrm{second}} \\ = 270 \mathrm{~W}
$$

We must bear in mind that this is a lower estimate since several avenues of power loss (e.g. swinging of hands, air resistance etc.) have been ignored. The interesting point is that we did not worry about the forces involved. The forces, mainly friction and those exerted on the leg by the muscles of the rest of the body, are hard to estimate. Static friction does no work and we bypassed the impossible task of estimating the work done by the muscles by taking recourse to the work-energy theorem. We can also see the advantage of a wheel. The wheel permits smooth locomotion without the continual starting and stopping in mammalian locomotion.
