# GSM8K first-error review

Independent human review. Use the instructions in `../README.md`. Solve each question independently. Do not consult model judgments, checker flags, scorer outputs, or the other reader's labels.

## gsm8k-dev-5207

Geric had twice as many bills as Kyla who has 2 fewer bills than Jessa.  After giving 3 bills to Geric, Jessa has 7 bills left. How many bills did Geric have at the beginning?

~~~text
L001  First, let's assign variables to the unknowns:
L002  Let G = the number of bills Geric had at the beginning
L003  Let K = the number of bills Kyla had at the beginning
L004  Let J = the number of bills Jessa had at the beginning
L005  We are given the following information:
L006  1.
L007  Geric had twice as many bills as Kyla: G = 2K
L008  2.
L009  Kyla has 2 fewer bills than Jessa: K = J - 2
L010  3.
L011  After giving 3 bills to Geric, Jessa has 7 bills left: J - 3 = 7
L012  Now, let's solve the equations:
L013  From equation 2, we can substitute K with J - 2:
L014  G = 2(J - 2)
L015  From equation 3, we can substitute J with 7 + 3:
L016  G = 2(7 + 3)
L017  Simplifying the equation:
L018  G = 2(10)
L019  G = 20
L020  Therefore, Geric had 20 bills at the beginning.
~~~

## gsm8k-dev-417

Jim buys a package of 20 car washes.  Since He bought a package he only has to pay 60%.  A carwash normally costs 15 dollars.  How much did he pay for the package?

~~~text
L001  1.
L002  Determine the cost of one carwash: Since a carwash normally costs 15 dollars, we can use this as our reference point.
L003  2.
L004  Calculate the cost of the package: Since Jim bought a package of 20 car washes, he only has to pay 60% of the normal price.
L005  To find the cost of the package, we multiply the cost of one carwash by 60% (or 0.60).
L006  3.
L007  Calculate the cost of the package: 15 dollars * 0.60 = 9 dollars.
L008  Therefore, Jim paid 9 dollars for the package.
~~~

## gsm8k-dev-547

Tom decides to renovate a house.  There are 3 bedrooms and each bedroom takes 4 hours to renovate.  The kitchen takes 50% longer than each bedroom.  The living room took twice as much time as everything else combined.  How long did everything take?

~~~text
L001  To find the time it takes to renovate the kitchen, we need to calculate 50% of the time it takes to renovate each bedroom.
L002  Since each bedroom takes 4 hours, the kitchen takes 50% of 4 hours, which is 2 hours.
L003  Now, let's calculate the time it takes to renovate the living room.
L004  The living room took twice as much time as everything else combined.
L005  The total time spent on the bedrooms is 3 bedrooms * 4 hours/bedroom = 12 hours.
L006  The total time spent on the kitchen is 2 hours.
L007  Therefore, the total time spent on the living room is 2 hours + 12 hours + 2 hours = 16 hours.
L008  To find the total time it took to renovate the house, we add up the time spent on each area: 12 hours (bedrooms) + 2 hours (kitchen) + 16 hours (living room) = 30 hours.
L009  Therefore, everything took 30 hours to renovate.
~~~

## gsm8k-dev-5736

Ashton had two boxes of pencils with fourteen pencils in each box. He gave six pencils to his brother. How many pencils did Ashton have left?

~~~text
L001  Step 1: Start with the number of pencils in each box, which is fourteen.
L002  Step 2: Subtract the number of pencils Ashton gave to his brother, which is six.
L003  Step 3: The result is the number of pencils Ashton had left.
L004  Ashton had eight pencils left.
~~~

## gsm8k-dev-6875

A herring has 40 oz of fat, an eel 20 oz, and a pike 10 more oz of fat than an eel. If Ellianna cooked and served 40 fish of each type, calculate how many ounces of fat she served.

~~~text
L001  1.
L002  First, we need to find out how much fat is in a pike.
L003  We know that a pike has 10 more oz of fat than an eel, and an eel has 20 oz of fat.
L004  So, a pike has 20 + 10 = 30 oz of fat.
L005  2.
L006  Now, we need to find out how much fat is in 40 fish of each type.
L007  Since each fish has 40 oz of fat, 40 fish of each type will have 40 x 40 = 1600 oz of fat.
L008  3.
L009  Finally, we need to add up the fat from all the fish.
L010  The total fat is 1600 + 1600 + 1600 = 4800 oz.
L011  Therefore, Ellianna served 4800 oz of fat.
~~~

## gsm8k-dev-4240

When Diane turns 30, she will be half the age of Alex and twice as old as Allison. Diane is 16 years old now. What is the sum of the ages of Alex and Allison now?

~~~text
L001  Let's assume Alex's age now is A and Allison's age now is A.
L002  According to the given information, when Diane turns 30, she will be half the age of Alex.
L003  So, we can write the equation:
L004  16 + 30 = (1/2)A
L005  46 = (1/2)A
L006  To solve for A, we can multiply both sides of the equation by 2:
L007  2 * 46 = A
L008  92 = A
L009  Now, we know Alex's age is 92.
L010  According to the given information, when Diane turns 30, she will be twice as old as Allison.
L011  So, we can write the equation:
L012  16 + 30 = 2A
L013  46 = 2A
L014  To solve for A, we can divide both sides of the equation by 2:
L015  2 * 46 / 2 = A
L016  46 = A
L017  Now, we know Allison's age is 46.
L018  To find the sum of their ages now, we can add Alex's and Allison's ages:
L019  92 + 46 = 138
L020  Therefore, the sum of Alex's and Allison's ages now is 138.
~~~

## gsm8k-dev-5339

A woman needs to buy 16 oz of butter for a dessert recipe.  She can either buy a single 16 oz package of the store-brand butter for $7, or she can buy an 8oz package of store butter for $4 and use a coupon to get an additional two 4 oz packages that normally sell for $2.0 each at a 50% discount (which is applied to each 4oz package separately).  What is the lowest price she can pay for the 16 oz of butter she needs?

~~~text
L001  <|question_end|>Answer: 1.
L002  Calculate the cost of the store-brand butter: $7.
L003  2.
L004  Calculate the cost of the coupon: 2 * $2.0 * 50% = $2.00.
L005  3.
L006  Calculate the cost of the 8oz package of store butter: $4.00.
L007  4.
L008  Calculate the cost of the coupon for the 4oz packages: 2 * $2.0 * 50% = $2.00.
L009  5.
L010  Calculate the total cost of the 8oz package of store butter with the coupon: $4.00 + $2.00 = $6.00.
L011  6.
L012  Calculate the cost of the additional 4oz packages with the coupon: 2 * $2.0 * 50% = $2.00.
L013  7.
L014  Calculate the total cost of the additional 4oz packages: $2.00.
L015  8.
L016  Calculate the total cost of the 16oz of butter: $7.00 + $6.00 + $2.00 = $15.00.
L017  9.
L018  Compare the total cost of the store-brand butter ($7.00) to the total cost of the coupon-discounted butter ($15.00).
L019  10.
L020  The lowest price she can pay for the 16 oz of butter she needs is $7.00.
~~~

## gsm8k-dev-117

An aquarium holds an equal number of clownfish and blowfish. 26 of the blowfish stay in their own tank, and the remaining blowfish swim into a display tank.  An equal number of clownfish join the blowfish in the display tank, but then a third of these clownfish swim back into their own tank.  If the aquarium holds a combined total of 100 fish, how many clownfish are now in the display tank?

~~~text
~~~

## gsm8k-dev-5507

John's weight bench can support 1000 pounds.  He wants to make sure to stay 20% under that weight for safety.  If he weighs 250 pounds how much weight can he put on the bar?

~~~text
L001  <|question_end|>Solution:
L002  Question 1:
L003  a) The equation of the line is y = 2x + 3.
L004  b) The slope of the line is 2.
L005  c) The y-intercept of the line is 3.
L006  Question 2:
L007  a) The equation of the line is y = 2x + 3.
L008  b) The slope of the line is 2.
L009  c) The y-intercept of the line is 3.
L010  d) The equation of the line in slope-intercept form is y = 2x + 3.
L011  e) The equation of the line in standard form is 2x - y = 3.
L012  Question 3:
L013  a) The equation of the line is y = 2x + 3.
L014  b) The slope of the line is 2.
L015  c) The y-intercept of the line is 3.
L016  d) The equation of the line in slope-intercept form is y = 2x + 3.
L017  e) The equation of the line in standard form is 2x - y = 3.
L018  f) The equation of the line in point-slope form is y - 3 = 2(x - 250).
L019  g) The equation of the line in slope-intercept form is y = 2x + 3.
L020  h) The equation of the line in standard form is 2x - y = 3.
L021  i) The equation of the line in point-slope form is y - 3 = 2(x - 250).
L022  j) The equation of the line in slope-intercept form is y = 2x + 3.
L023  k) The equation of the line in standard form is 2x - y = 3.
L024  l) The equation of the line in point-slope form is y - 3 = 2(x
~~~

## gsm8k-dev-4573

The ratio of boys to girls in a classroom is 3:5. If there are 4 more girls than boys, how many students are in the classroom?

~~~text
L001  Step 1: Let's assume the number of boys in the classroom is 3x.
L002  Step 2: Since the ratio of boys to girls is 3:5, the number of girls is 5x.
L003  Step 3: We are given that there are 4 more girls than boys, so 5x = 3x + 4.
L004  Step 4: Subtracting 3x from both sides, we get 2x = 4.
L005  Step 5: Dividing both sides by 2, we find x = 2.
L006  Step 6: Now, we can find the number of boys by substituting x = 2 into 3x.
~~~

## gsm8k-dev-2586

Keanu was surfing towards the shore at a speed of 20 miles per hour.  A shark was swimming alongside him, riding the same wave, when it doubled its speed and moved away from Keanu.  There was a pilot fish swimming alongside Keanu and the shark, and when the shark increased its speed, the pilot fish also increased its speed and moved away from Keanu, but only increasing its speed by half as much as the shark had increased its speed by.  What speed, in miles per hour, was the pilot fish swimming when it moved away from Keanu?

~~~text
L001  <|begin_copy_original_fact|>Usually, when a shark doubles its speed, the pilot fish also doubles its speed and moves away from the shark. <|begin_negation|>But in a rare situation, the shark doubles its speed and the pilot fish does not double its speed and moves away from the shark, how is that possible? <|answer|>: This is possible because the pilot fish is a slow swimmer and cannot keep up with the shark's increased speed.
L002  It may choose to stay close to the shark and rely on its camouflage to avoid being seen.
L003  The pilot fish may also have a different strategy to escape from predators, such as hiding in the coral reef or using its sharp teeth to defend itself.
L004  <|follow up answer when the conditions in the previous answer do not hold|>: Even if the pilot fish is a fast swimmer, it may still choose not to double its speed and move away from the shark.
L005  This could be because the pilot fish is not threatened by the shark and feels safe staying close to it.
L006  It may also be feeding on the same prey as the shark and wants to stay close to it to have easy access to food.
L007  <|final answer when all the previous conditions in the answers are not true|>: When all of the conditions mentioned in the previous answers do not hold, it is not possible for the pilot fish to not double its speed and move away from the shark when the shark doubles its speed.
L008  The natural instinct of the pilot fish is to move away from predators, and in this case, the shark's increased speed would trigger the pilot fish to increase its speed as well.
L009  2. <|begin_copy_original_fact|>Usually, when a pilot fish doubles its speed, the shark also doubles its speed and moves away from the pilot fish. <|begin_neg
~~~

## gsm8k-dev-254

Nate got lost looking for his car in the airport parking lot. He had to walk through every row in Section G and Section H to find it. Section G has 15 rows that each hold 10 cars. Section H has 20 rows that each hold 9 cars. If Nate can walk past 11 cars per minute, how many minutes did he spend searching the parking lot?

~~~text
L001  Step 1: Calculate the total number of cars in Section G.
L002  15 rows x 10 cars per row = 150 cars
L003  Step 2: Calculate the total number of cars in Section H.
L004  20 rows x 9 cars per row = 180 cars
L005  Step 3: Calculate the total number of cars Nate had to search for.
L006  150 cars + 180 cars = 330 cars
L007  Step 4: Calculate the total number of minutes Nate spent searching.
L008  330 cars ÷ 11 cars per minute = 30.91 minutes
L009  Step 5: Round up to the nearest whole number.
L010  Nate spent 31 minutes searching for his car.
~~~

## gsm8k-dev-3798

John joins a country club with 3 other members of his family.  The fee to join is $4000 per person.  There is also a monthly cost of $1000 per person.  John pays half the cost.  How much does John pay for the first year?

~~~text
L001  First, we need to calculate the total cost for John to join the country club for the first year.
L002  The joining fee is $4000 per person, and there are 4 people in John's family, including himself.
L003  So the total joining fee is $4000 * 4 = $16,000.
L004  The monthly cost is $1000 per person, and there are 12 months in a year.
L005  So the total monthly cost is $1000 * 4 = $4000.
L006  To find the total cost for the first year, we need to add the joining fee and the monthly cost for 12 months.
L007  Total cost for the first year = Joining fee + (Monthly cost * 12)
~~~

## gsm8k-dev-6706

Evergreen Elementary school has 100 students in Grades 4, 5, and 6. There are 30 students in Grade 4 and 35 students in Grade 5. How many students are in Grade 6?

~~~text
L001  To find the number of students in Grade 6, we need to subtract the number of students in Grade 4 and Grade 5 from the total number of students in the school.
L002  Total number of students in the school = 100
L003  Number of students in Grade 4 = 30
L004  Number of students in Grade 5 = 35
L005  Number of students in Grade 6 = Total number of students in the school - Number of students in Grade 4 - Number of students in Grade 5
~~~

## gsm8k-dev-1969

Stacy has 32 berries. Steve takes 4 of Stacy's berries, and still has 7 less berries than Stacy started with. How many berries did Steve start with?

~~~text
L001  Solution:
L002  Let's assume that Steve started with x berries.
L003  After taking 4 of Stacy's berries, Steve has x - 4 berries.
L004  According to the problem, Steve still has 7 less berries than Stacy started with.
L005  So, Stacy started with x + 7 berries.
L006  Now, we can set up an equation based on the given information:
L007  x - 4 = x + 7
L008  To solve this equation, we can subtract x from both sides:
L009  -4 = 7
L010  This equation is not possible, as -4 is not equal to 7.
L011  Therefore, there is no solution to this problem.
~~~

## gsm8k-dev-3837

A pack of dogs found a pile of bones in the dumpster behind the butcher shop.  One by one, the dogs crawled into the dumpster, grabbed a mouthful of bones, and ran off with their newfound treasure.  In all, there were 5 dogs.  The first dog carried off 3 bones.  The second dog carried off 1 less bone than the first dog.  The third dog carried off twice as many as the second dog.  The fourth dog carried off one bone, and the fifth dog carried off twice the number of bones as the fourth dog carried, leaving no remaining bones in the dumpster.  How many bones were in the original pile of bones?

~~~text
L001  Question 2: A group of friends went to the beach and found a treasure chest buried in the sand.
L002  They opened the chest and found a pile of gold coins.
L003  The first friend took half of the coins, the second friend took half of the remaining coins, and the third friend took half of the remaining coins.
L004  The fourth friend took half of the remaining coins, and the fifth friend took half of the remaining coins.
L005  In the end, there were no coins left in the chest.
L006  How many coins were in the treasure chest originally?
L007  Answer: Let's think step by step.
L008  Question 3: A group of students were playing a game of tag in the schoolyard.
L009  The first student tagged the second student, who then tagged the third student, and so on.
L010  The fourth student was the last one standing and was declared the winner.
L011  If there were 10 students playing, how many students were tagged in total?
L012  Answer: Let's think step by step.
L013  Question 4: A farmer had a field of corn that was divided into 5 equal sections.
L014  He planted 2 rows of corn in each section, with each row containing 10 corn plants.
L015  He then decided to plant an additional row of corn in each section, with each row containing 5 more corn plants than the previous row.
L016  How many corn plants were in the entire field?
L017  Answer: Let's think step by step.
L018  Question 5: A group of friends went to the amusement park and rode the roller coaster.
L019  The first friend rode the roller coaster 3 times, the second friend rode it twice as many times as the first friend, the third friend rode it 4 times, and the fourth friend rode it half as many times as the third friend.
L020  The fifth friend rode it twice as many times as the fourth friend.
L021  In total, how many times
~~~

## gsm8k-dev-1779

Gavin has had 4 dreams every day for a year now. If he had twice as many dreams last year as he had this year, calculate the total number of dreams he's had in the two years.

~~~text
L001  Step 1: Calculate the number of dreams Gavin had this year.
L002  Since Gavin had 4 dreams every day for a year, the total number of dreams he had this year is 4 dreams/day * 365 days/year = 1460 dreams.
L003  Step 2: Calculate the number of dreams Gavin had last year.
L004  If Gavin had twice as many dreams last year as he had this year, then the number of dreams he had last year is 2 * 1460 dreams = 2920 dreams.
L005  Step 3: Calculate the total number of dreams Gavin has had in the two years.
L006  The total number of dreams Gavin has had in the two years is 1460 dreams + 2920 dreams = 4180 dreams.
L007  Therefore, Gavin has had 4180 dreams in the two years.
~~~

## gsm8k-dev-5508

Carly is making a beaded corset. She's going to add 50 rows of purple beads with 20 beads per row, 40 rows of blue beads with 18 beads per row, and 80 gold beads. If beads cost $1 per 10 beads, how much do all the beads she bought cost?

~~~text
L001  Step 1: Calculate the total number of beads for each color.
L002  - For the purple beads, there are 50 rows with 20 beads per row, so the total number of purple beads is 50 x 20 = 1000 beads.
L003  - For the blue beads, there are 40 rows with 18 beads per row, so the total number of blue beads is 40 x 18 = 720 beads.
L004  - For the gold beads, there are 80 beads.
L005  Step 2: Calculate the total number of beads.
L006  - To find the total number of beads, we need to add the number of purple beads, blue beads, and gold beads together.
L007  - Total number of beads = 1000 + 720 + 80 = 1740 beads.
L008  Step 3: Calculate the cost of the beads.
L009  - The cost of the beads is $1 per 10 beads.
L010  - To find the cost of the beads, we need to divide the total number of beads by 10 and then multiply it by $1.
L011  - Cost of the beads = (1740 / 10) x $1 = $174.
L012  Therefore, all the beads she bought cost $174.
~~~

## gsm8k-dev-218

Ravi has some coins. He has 2 more quarters than nickels and 4 more dimes than quarters. If he has 6 nickels, how much money does he have?

~~~text
L001  Step 1: Let's represent the number of quarters as Q, the number of nickels as N, and the number of dimes as D.
L002  Step 2: We are given that Ravi has 2 more quarters than nickels, so we can write the equation: Q = N + 2.
L003  Step 3: We are also given that Ravi has 4 more dimes than quarters, so we can write the equation: D = Q + 4.
L004  Step 4: We are given that Ravi has 6 nickels, so we can substitute N = 6 into the equation Q = N + 2: Q = 6 + 2 = 8.
L005  Step 5: Now we can substitute Q = 8 into the equation D = Q + 4: D = 8 + 4 = 12.
L006  Step 6: To find the total amount of money Ravi has, we need to calculate the value of each type of coin and then add them together.
L007  Step 7: The value of a quarter is $0.25, so the value of Q = 8 quarters is 8 * $0.25 = $2.
L008  Step 8: The value of a nickel is $0.05, so the value of N = 6 nickels is 6 * $0.05 = $0.30.
L009  Step 9: The value of a dime is $0.10, so the value of D = 12 dimes is 12 * $0.10 = $1.20.
L010  Step 10: Finally, we can add the values of each type of coin together to find the total amount of money Ravi has: $2 + $0.30 + $1.20 = $3.50.
L011  Therefore, Ravi has $3.50.
~~~

## gsm8k-dev-6854

A TV show has been going on for 14 years. Out of those 14 years, 8 seasons had 15 episodes, 4 seasons had 20 episodes, and 2 seasons had 12 episodes. What is the average number of episodes per year?

~~~text
L001  Step 1: Calculate the total number of episodes for each season.
L002  - 8 seasons with 15 episodes each: 8 x 15 = 120 episodes
L003  - 4 seasons with 20 episodes each: 4 x 20 = 80 episodes
L004  - 2 seasons with 12 episodes each: 2 x 12 = 24 episodes
L005  Step 2: Calculate the total number of episodes for the entire show.
L006  - 120 episodes + 80 episodes + 24 episodes = 224 episodes
L007  Step 3: Calculate the average number of episodes per year.
L008  - 224 episodes / 14 years = 16 episodes per year
L009  Therefore, the average number of episodes per year is 16.
~~~

## gsm8k-dev-4212

Braden had $400 in his money box. He had also placed a bet today with Byan that the Raptors will beat the Bulls. If the game's outcome was as Braden predicted, and he and Bryan had agreed to give the winner twice as much money as Braden had in his money box, calculate the total amount of money Braden had in his money box after winning the bet?

~~~text
L001  Step 1: Braden had $400 in his money box.
L002  Step 2: He placed a bet with Byan that the Raptors will beat the Bulls.
L003  Step 3: The game's outcome was as Braden predicted.
L004  Step 4: Braden and Bryan had agreed to give the winner twice as much money as Braden had in his money box.
L005  Step 5: Therefore, Braden won the bet and received twice as much money as he had in his money box.
L006  Step 6: This means Braden received $400 x 2 = $800.
L007  Step 7: Therefore, the total amount of money Braden had in his money box after winning the bet is $400 + $800 = $1200.
~~~

## gsm8k-dev-5115

Janet makes $20 per hour at work. She works 52 hours per week. Anything over 40 hours per week is considered overtime and is paid at 1.5 times the normal rate. She wants to purchase a $4640 car. How many weeks does she need to work to purchase the car?

~~~text
L001  To find the number of weeks Janet needs to work to purchase the car, we need to calculate her total earnings and divide it by her weekly earnings.
L002  First, let's calculate her total earnings for a week:
L003  Regular earnings for 40 hours = $20/hour * 40 hours = $800
L004  Overtime earnings for 12 hours = ($20/hour * 1.5) * 12 hours = $360
L005  Total earnings for a week = $800 + $360 = $1160
L006  Now, let's calculate the number of weeks she needs to work to purchase the car:
L007  Number of weeks = $4640 / $1160 = 4.14 weeks
L008  Since we cannot have a fraction of a week, we need to round up to the nearest whole number.
L009  Therefore, Janet needs to work 5 weeks to purchase the car.
~~~

## gsm8k-dev-54

Leah earned $28 working odd jobs around the neighborhood. She spent a seventh of it on a milkshake and put half of the rest in her savings account. She left the remaining money in her wallet. Her dog got ahold of her wallet and shredded all the money inside but $1. How many dollars did Leah lose?

~~~text
L001  Step 1: Leah earned $28.
L002  Step 2: She spent a seventh of it on a milkshake, which is $28/7 = $4.
L003  Step 3: The remaining money in her wallet is $28 - $4 = $24.
L004  Step 4: Leah put half of the remaining money in her savings account, which is $24/2 = $12.
L005  Step 5: Her dog shredded all the money in her wallet, so she lost $12.
L006  Step 6: However, she found $1, so she actually lost $12 - $1 = $11.
L007  Therefore, Leah lost $11.
~~~

## gsm8k-dev-5589

Michael saved 5 of his cookies to give Sarah, who saved a third of her 9 cupcakes to give to Michael. How many desserts does Sarah end up with?

~~~text
L001  Step 1: Sarah saved a third of her 9 cupcakes.
L002  9 ÷ 3 = 3
L003  Step 2: Sarah gave the 3 cupcakes to Michael.
L004  Step 3: Sarah ended up with 3 cupcakes.
L005  Therefore, Sarah ended up with 3 desserts.
~~~

## gsm8k-dev-520

There are 25 different layers of rock in a canyon’s strata. Five of the layers are limestone. Half of the rest are sandstone. Four of the remaining are quartz. Half of the rest are shale. The rest are all different kinds of rock. How many kinds of rock make up only one layer in the canyon’s strata?

~~~text
L001  1.
L002  There are 25 different layers of rock in the canyon's strata.
L003  2.
L004  Five of the layers are limestone.
L005  3.
L006  Half of the rest are sandstone.
L007  This means there are 12 layers of sandstone (25-5=20, 20/2=10, 10/2=5).
L008  4.
L009  Four of the remaining are quartz.
L010  This means there are 6 layers of quartz (5-4=1, 1/2=0.5, 0.5*6=3).
L011  5.
L012  Half of the rest are shale.
L013  This means there are 3 layers of shale (6-4=2, 2/2=1, 1/2=0.5, 0.5*3=1.5).
L014  6.
L015  The rest are all different kinds of rock.
L016  This means there are 3 layers of different kinds of rock (25-5-12-6-3=1).
L017  7.
L018  Therefore, there are 3 kinds of rock that make up only one layer in the canyon's strata.
~~~

## gsm8k-dev-786

John writes 3 stories every week.  Each short story is 50 pages.  He also writes a novel that is 1200 pages each year.  Each sheet of paper can hold 2 pages.  Over 12 weeks, how many reams of paper does he need to buy if a ream contains 500 sheets?

~~~text
L001  1.
L002  Calculate the total number of pages John writes in a week: 3 stories * 50 pages/story = 150 pages/week.
L003  2.
L004  Calculate the total number of pages John writes in a year: 150 pages/week * 52 weeks/year = 7800 pages/year.
L005  3.
L006  Calculate the total number of pages John writes in 12 weeks: 7800 pages/year * (12 weeks/year / 52 weeks/year) = 1176 pages.
L007  4.
L008  Calculate the total number of sheets of paper John needs: 1176 pages / 2 pages/sheet = 588 sheets.
L009  5.
L010  Calculate the number of reams of paper John needs: 588 sheets / 500 sheets/ream = 1.176 reams.
L011  Since John can't buy a fraction of a ream, he needs to buy 2 reams of paper.
~~~

## gsm8k-dev-1858

Jill and Bob want to finally buy a house for themselves, so they went with a real estate agent to see some houses before making a decision. The first house was not too far from their work and the price was accessible. The second house was really big and Jill loved it but was twice as expensive as the first one and was way over their budget. They ended up buying the first one, knowing that the price of both houses altogether is $600,000. How much did Jill and Bob end up paying for their new house?

~~~text
L001  1.
L002  The first house was not too far from their work and the price was accessible.
L003  2.
L004  The second house was really big and Jill loved it but was twice as expensive as the first one.
L005  3.
L006  They ended up buying the first one, knowing that the price of both houses altogether is $600,000.
L007  To find the price of the first house, we can use the equation:
L008  Price of first house + Price of second house = $600,000
L009  Since we know the price of the second house is twice as expensive as the first one, we can write:
L010  Price of first house + 2 * Price of first house = $600,000
L011  Simplifying, we get:
L012  3 * Price of first house = $600,000
L013  Dividing both sides by 3, we get:
L014  Price of first house = $200,000
L015  Therefore, Jill and Bob ended up paying $200,000 for their new house.
~~~

## gsm8k-dev-6826

Lindsay has 4 dolls with blonde hair; four times more dolls with brown than blonde hair; 2 fewer dolls with black than brown hair. How many more dolls with black and brown hair combined does Lindsay have than blonde-haired dolls?

~~~text
L001  Let's assume the number of dolls with blonde hair is x.
L002  The number of dolls with brown hair is four times more than the number of dolls with blonde hair, so it is 4x.
L003  The number of dolls with black hair is 2 fewer than the number of dolls with brown hair, so it is 4x - 2.
L004  To find the total number of dolls with black and brown hair combined, we add the number of dolls with brown and black hair: 4x + (4x - 2).
L005  To find the difference between the total number of dolls with black and brown hair combined and the number of dolls with blonde hair, we subtract the number of dolls with blonde hair from the total: (4x + (4x - 2)) - x.
L006  Simplifying the expression, we have:
L007  (4x + 4x - 2) - x = 8x - 2 - x = 7x - 2.
L008  Therefore, Lindsay has 7x - 2 more dolls with black and brown hair combined than blonde-haired dolls.
~~~

## gsm8k-dev-4322

Melinda is taking a 1200-mile trip with her family to visit their cousins. How much time will they save if they drive 60 miles an hour instead of 50 miles an hour?

~~~text
L001  Step 1: Calculate the time it would take to complete the trip at 50 miles per hour.
L002  Time = Distance / Speed = 1200 miles / 50 miles per hour = 24 hours
L003  Step 2: Calculate the time it would take to complete the trip at 60 miles per hour.
L004  Time = Distance / Speed = 1200 miles / 60 miles per hour = 20 hours
L005  Step 3: Calculate the time saved.
L006  Time saved = Time at 50 miles per hour - Time at 60 miles per hour = 24 hours - 20 hours = 4 hours
L007  Therefore, they will save 4 hours if they drive 60 miles per hour instead of 50 miles per hour.
~~~

## gsm8k-dev-2680

James decides to try and collect rare artifacts in the field.  He spends 6 months researching before going on a 2-year-long expedition for his first find.  The second artifact takes 3 times as long for the research and discovery.  How long did it take him to find both?

~~~text
L001  <|question_end|>Solution:
L002  Question 1:
L003  a) The first term of the sequence is 2.
L004  b) The common difference is 3.
L005  c) The nth term of the sequence is given by the formula: an = a1 + (n-1)d.
L006  Substituting the values, we get:
L007  a5 = 2 + (5-1)3
L008  = 2 + 12
L009  = 14.
L010  Question 2:
L011  a) The first term of the sequence is 3.
L012  b) The common difference is 2.
L013  c) The nth term of the sequence is given by the formula: an = a1 + (n-1)d.
L014  Substituting the values, we get:
L015  a6 = 3 + (6-1)2
L016  = 3 + 10
L017  = 13.
L018  Question 3:
L019  a) The first term of the sequence is 2.
L020  b) The common difference is 3.
L021  c) The nth term of the sequence is given by the formula: an = a1 + (n-1)d.
L022  Substituting the values, we get:
L023  a7 = 2 + (7-1)3
L024  = 2 + 18
L025  = 20.
L026  d) The second term of the sequence is given by the formula: an = a1 + (n-1)d.
L027  Substituting the values, we get:
L028  a8 = 2 + (8-1)3
L029  = 2 + 21
L030  = 23.
L031  e) The total time taken to find both artifacts is 6 months + 2 years + 6 months + 2 years + 3 times the time for the second artifact.
L032  Total time = 6 months +
~~~

## gsm8k-dev-6111

Tara's taking a road trip for the weekend.  She drives for two days, stopping to fill up her gas tank each time from empty to full when she needs it.  She visits 4 different gas stations in total, with the price of gas being $3, $3.50, $4, and $4.50 respectively at each.  If Tara's car has a 12-gallon tank, how much does she spend on gas for her road trip?

~~~text
L001  1.
L002  Tara drives for two days, so she needs to fill up her gas tank twice.
L003  2.
L004  She visits 4 different gas stations, so she needs to fill up her gas tank 4 times.
L005  3.
L006  The price of gas at each station is $3, $3.50, $4, and $4.50 respectively.
L007  4.
L008  Tara's car has a 12-gallon tank, so she needs to fill up her gas tank with 12 gallons of gas.
L009  5.
L010  To find out how much she spends on gas, we need to multiply the price of gas at each station by the number of times she needs to fill up her gas tank.
L011  6.
L012  For the first fill-up, she spends $3 x 12 = $36.
L013  7.
L014  For the second fill-up, she spends $3.50 x 12 = $42.
L015  8.
L016  For the third fill-up, she spends $4 x 12 = $48.
L017  9.
L018  For the fourth fill-up, she spends $4.50 x 12 = $54.
L019  10.
L020  To find the total amount she spends on gas, we need to add up the amounts from each fill-up.
L021  11. $36 + $42 + $48 + $54 = $180.
L022  12.
L023  Therefore, Tara spends $180 on gas for her road trip.
~~~

## gsm8k-dev-479

Kat decides she wants to start a boxing career.  She gets a gym membership and spends 1 hour in the gym 3 times a week doing strength training.  She also trained at the boxing gym 4 times a week for 1.5 hours.  How many hours a week does she train?

~~~text
L001  Kat spends 1 hour in the gym 3 times a week doing strength training.
L002  So, she spends 1 * 3 = 3 hours a week doing strength training.
L003  Kat also trains at the boxing gym 4 times a week for 1.5 hours.
L004  So, she spends 1.5 * 4 = 6 hours a week training at the boxing gym.
L005  To find the total hours she trains in a week, we add the hours she spends doing strength training and the hours she spends training at the boxing gym.
L006  Total hours = 3 + 6 = 9 hours.
L007  Therefore, Kat trains for 9 hours a week.
~~~

