# T5 router training: arithmetic flag verification

Each flag below is a line where the arithmetic checker recomputed an equation and got a different number. Decide whether the line really contains an arithmetic mistake as written. Use `arithmetic_error` for a genuine wrong result, `not_an_error` for a parsing artifact, an allowed rounding, a list number or other formatting, and `unsure` when you cannot tell. Give a short rationale for every row. Judge only the arithmetic of the flagged line, not the rest of the reasoning. The packet omits the answer key and the draft's score on purpose.

39 flags in 36 drafts. Record verdicts in the matching CSV.

## gsm8k-train-8

**Question** Alexis is applying for a new job and bought a new set of business clothes to wear to the interview. She went to a department store with a budget of $200 and spent $30 on a button-up shirt, $46 on suit pants, $38 on a suit coat, $11 on socks, and $18 on a belt. She also purchased a pair of shoes, but lost the receipt for them. She has $16 left from her budget. How much did Alexis pay for the shoes?

- **L001** 1.
- **L002** Alexis spent $30 on a button-up shirt, $46 on suit pants, $38 on a suit coat, $11 on socks, and $18 on a belt.
- **L003** 2.
- **L004** She also purchased a pair of shoes, but lost the receipt for them.
- **L005** 3.
- **L006** She has $16 left from her budget.
- **L007** 4.
- **L008** We can subtract the total amount she spent from her budget to find out how much she spent on the shoes.
- **L009** 5. $200 - ($30 + $46 + $38 + $11 + $18) = $200 - $137 = $63.
- **L010** 6.
- **L011** Since she has $16 left, she must have spent $63 on the shoes.

**Checker flags**

- **L009**: `$200 - ($30 + $46 + $38 + $11 + $18) = $200` states 200, recomputed 57

## gsm8k-train-43

**Question** An earthquake caused four buildings to collapse. Experts predicted that each following earthquake would have double the number of collapsing buildings as the previous one, since each one would make the foundations less stable. After three more earthquakes, how many buildings had collapsed including those from the first earthquake?

- **L001** Step 1: The first earthquake caused four buildings to collapse.
- **L002** Step 2: The second earthquake caused double the number of buildings to collapse, which is 4 x 2 = 8 buildings.
- **L003** Step 3: The third earthquake caused double the number of buildings to collapse, which is 8 x 2 = 16 buildings.
- **L004** Step 4: The fourth earthquake caused double the number of buildings to collapse, which is 16 x 2 = 32 buildings.
- **L005** Step 5: After three more earthquakes, the total number of collapsed buildings would be 4 + 8 + 16 + 32 = 56 buildings.

**Checker flags**

- **L005**: `4 + 8 + 16 + 32 = 56` states 56, recomputed 60

## gsm8k-train-76

**Question** A garden produced 237 potatoes, 60 fewer cucumbers and twice as many peppers than the cucumbers. How many vegetables did the garden produce?

- **L001** Let's assume the number of cucumbers produced is x.
- **L002** The number of peppers produced is twice the number of cucumbers, so it is 2x.
- **L003** The total number of vegetables produced is the sum of the number of potatoes, cucumbers, and peppers, which is 237 + x + 2x.
- **L004** Given that the number of cucumbers produced is 60 fewer than the number of peppers, we can write the equation:
- **L005** x = 2x - 60
- **L006** To solve this equation, we can subtract 2x from both sides:
- **L007** -x = -60
- **L008** Then, we can multiply both sides by -1:
- **L009** x = 60
- **L010** Now, we can substitute the value of x back into the equation to find the total number of vegetables produced:
- **L011** Total number of vegetables = 237 + 60 + 2(60) = 237 + 60 + 120 = 447
- **L012** Therefore, the garden produced 447 vegetables.

**Checker flags**

- **L011**: `237 + 60 + 120 = 447` states 447, recomputed 417

## gsm8k-train-239

**Question** Frank has 7 one-dollar bills, 4 five-dollar bills, 2 ten-dollar bills, and 1 twenty-dollar bill. He goes to buy peanuts, which cost $3 a pound. He buys what he wants and has $4 in change. He plans to eat the peanuts all in one week. How many pounds does he eat on average per day?

- **L001** 1.
- **L002** Frank has a total of $7 + $20 + $40 + $20 = $87.
- **L003** 2.
- **L004** He spends $3 on peanuts, leaving him with $87 - $3 = $84.
- **L005** 3.
- **L006** He has $4 in change, so he must have spent $4 + $84 = $88 on peanuts.
- **L007** 4.
- **L008** Since he plans to eat the peanuts all in one week, he eats $88 / 7 = $12.86 worth of peanuts per day.
- **L009** 5.
- **L010** Since there are 16 ounces in a pound, he eats $12.86 / $3 = 4.29 pounds of peanuts per day.
- **L011** 6.
- **L012** Therefore, he eats an average of 4.29 pounds of peanuts per day.

**Checker flags**

- **L008**: `$88 / 7 = $12.86` states 643/50, recomputed 88/7

## gsm8k-train-317

**Question** Madeline spends 18 hours a week in class. She spends 4 hours per day working on homework. She spends 8 hours per day sleeping. She works part-time 20 hours per week. How many hours left over does Madeline have?

- **L001** 1.
- **L002** Madeline spends 18 hours a week in class.
- **L003** 2.
- **L004** She spends 4 hours per day working on homework, so she spends 4 * 7 = 28 hours per week on homework.
- **L005** 3.
- **L006** She spends 8 hours per day sleeping, so she spends 8 * 7 = 56 hours per week sleeping.
- **L007** 4.
- **L008** She works part-time 20 hours per week.
- **L009** 5.
- **L010** To find the total hours Madeline spends per week, we add up the hours she spends in class, on homework, sleeping, and working: 18 + 28 + 56 + 20 = 118 hours per week.
- **L011** 6.
- **L012** To find the hours left over, we subtract the total hours Madeline spends per week from 168 (the total number of hours in a week): 168 - 118 = 50 hours.
- **L013** Therefore, Madeline has 50 hours left over.

**Checker flags**

- **L010**: `18 + 28 + 56 + 20 = 118` states 118, recomputed 122

## gsm8k-train-563

**Question** There are 84 people waiting in line to ride a roller coaster at an amusement park.  The roller coaster has 7 cars, and each car seats 2 people.  How many times will the ride operator have to run the roller coaster to give everyone in line a turn?

- **L001** 1.
- **L002** First, we need to find out how many people can ride the roller coaster at once.
- **L003** Since each car seats 2 people, we can divide the total number of people (84) by 2 to get the maximum number of people that can ride at once. 84 ÷ 2 = 42.
- **L004** 2.
- **L005** Next, we need to find out how many times the ride operator needs to run the roller coaster to give everyone in line a turn.
- **L006** Since there are 7 cars and each car can hold 2 people, we can multiply the number of cars (7) by the number of people that can ride at once (42) to get the total number of people that can ride at once. 7 x 42 = 294.
- **L007** 3.
- **L008** Finally, we can divide the total number of people in line (84) by the total number of people that can ride at once (294) to find out how many times the ride operator needs to run the roller coaster. 84 ÷ 294 = 0.28.
- **L009** 4.
- **L010** Since we can't have a fraction of a ride, we need to round up to the nearest whole number.
- **L011** This means that the ride operator needs to run the roller coaster at least 1 time to give everyone in line a turn.
- **L012** 5.
- **L013** However, we also need to consider that the ride operator may need to make multiple runs to accommodate all 84 people in line.
- **L014** This means that the ride operator may need to run the roller coaster more than once to give everyone in line a turn.
- **L015** 6.
- **L016** To find out how many times the ride operator needs to run the roller coaster, we can divide the total number of people in line (84) by the number of people that can ride at once (294) and round up to the nearest whole number. 84 ÷ 294 = 0.28.
- **L017** Rounded up, this means that the ride operator needs to

**Checker flags**

- **L008**: `84 ÷ 294 = 0.28` states 7/25, recomputed 2/7
- **L016**: `84 ÷ 294 = 0.28` states 7/25, recomputed 2/7

## gsm8k-train-997

**Question** Ittymangnark and Kingnook are an Eskimo couple living in the most northern region of the Alaskan wilderness.  Together, they live with their child, Oomyapeck.  Every day Ittymangnark catches enough fish for the three of them to eat for the day and they split the fish equally between the three of them.  But after they have split the fish, they give Oomyapeck all of the eyes, who gives two of the eyes to his dog and eats the rest himself.  How many fish will each of them be given to eat if Oomyapeck eats 22 eyes in a day?

- **L001** 1.
- **L002** Ittymangnark catches enough fish for the three of them to eat for the day.
- **L003** 2.
- **L004** They split the fish equally between the three of them.
- **L005** 3.
- **L006** Oomyapeck eats 22 eyes in a day.
- **L007** 4.
- **L008** Oomyapeck gives two of the eyes to his dog.
- **L009** 5.
- **L010** Oomyapeck eats the rest of the eyes himself.
- **L011** To find the answer, we need to subtract the two eyes given to the dog from the total number of eyes Oomyapeck ate.
- **L012** This leaves us with 20 eyes.
- **L013** Since there are three people, each person will get 20/3 = 6.67 eyes.
- **L014** However, since we cannot have a fraction of an eye, we round down to 6 eyes for each person.

**Checker flags**

- **L013**: `20/3 = 6.67` states 667/100, recomputed 20/3

## gsm8k-train-2464

**Question** A mother is making her own bubble mix out of dish soap and water for her two-year-old son.  The recipe she is following calls for 3 tablespoons of soap for every 1 cup of water.  If the container she hopes to store the bubble mix in can hold 40 ounces of liquid, and there are 8 ounces in a cup of water, how many tablespoons of soap should she add to the container (assuming that the soap itself doesn't count towards the capacity of the container)?

- **L001** 1.
- **L002** First, we need to convert the capacity of the container from ounces to cups.
- **L003** Since there are 8 ounces in a cup, the container can hold 5 cups of liquid.
- **L004** 2.
- **L005** Next, we need to figure out how many cups of water the recipe calls for.
- **L006** Since the recipe calls for 3 tablespoons of soap for every 1 cup of water, we can set up a proportion: 3 tablespoons/1 cup = x tablespoons/5 cups.
- **L007** 3.
- **L008** To solve for x, we can cross-multiply: 3 tablespoons * 5 cups = 1 cup * x tablespoons.
- **L009** This gives us 15 tablespoons of soap needed for the recipe.
- **L010** 4.
- **L011** However, we also need to account for the fact that the soap itself doesn't count towards the capacity of the container.
- **L012** This means we need to subtract the volume of the soap from the total volume of the container.
- **L013** Since there are 8 ounces in a cup, we can convert the volume of the soap from tablespoons to cups: 15 tablespoons * (1/8) = 1.875 cups.
- **L014** 5.
- **L015** Finally, we subtract the volume of the soap from the total volume of the container: 5 cups - 1.875 cups = 3.125 cups.
- **L016** This means that the mother should add 3.125 cups of water to the container, or approximately 3.125 cups * 8 ounces = 25 ounces of water.

**Checker flags**

- **L013**: `(1/8) = 1.875` states 15/8, recomputed 1/8

## gsm8k-train-2830

**Question** Derek finally gets his own allowance. He puts $2 away in January, $4 away in February, $8 away in March, $16 away in April and follows this savings pattern through to December. How much money does he have to spare and save by December?

- **L001** In January, Derek saves $2.
- **L002** In February, Derek saves $4.
- **L003** In March, Derek saves $8.
- **L004** In April, Derek saves $16.
- **L005** In May, Derek saves $32.
- **L006** In June, Derek saves $64.
- **L007** In July, Derek saves $128.
- **L008** In August, Derek saves $256.
- **L009** In September, Derek saves $512.
- **L010** In October, Derek saves $1024.
- **L011** In November, Derek saves $2048.
- **L012** In December, Derek saves $4096.
- **L013** To find out how much money Derek has to spare and save by December, we need to add up all the money he saved each month.
- **L014** $2 + $4 + $8 + $16 + $32 + $64 + $128 + $256 + $512 + $1024 + $2048 + $4096 = $20,924
- **L015** Therefore, Derek has $20,924 to spare and save by December.

**Checker flags**

- **L014**: `$2 + $4 + $8 + $16 + $32 + $64 + $128 + $256 + $512 + $1024 + $2048 + $4096 = $20,924` states 20924, recomputed 8190

## gsm8k-train-3055

**Question** Anthony keeps a bottle of vinegar in his cupboard for 2 years. Each year 20% of the vinegar evaporates. What percent of the vinegar is left after 2 years?

- **L001** Step 1: Calculate the amount of vinegar that evaporates each year.
- **L002** 20% of the vinegar evaporates each year.
- **L003** Step 2: Calculate the amount of vinegar left after the first year.
- **L004** 100% - 20% = 80% of the vinegar is left after the first year.
- **L005** Step 3: Calculate the amount of vinegar left after the second year.
- **L006** 80% of the vinegar is left after the first year.
- **L007** 80% of the remaining vinegar is left after the second year.
- **L008** Step 4: Calculate the final amount of vinegar left.
- **L009** 80% of 80% of the vinegar is left after the second year.
- **L010** Step 5: Calculate the final percentage of vinegar left.
- **L011** (80% of 80%) of the vinegar is left after the second year.
- **L012** Therefore, (80% of 80%) of the vinegar is left after 2 years.

**Checker flags**

- **L004**: `100% - 20% = 80` states 80, recomputed 4/5

## gsm8k-train-3138

**Question** Milo's parents tell him that he can win cash rewards for good grades. He will get $5 times the average grade he gets. He gets three 2s, four 3s, a 4, and a 5. How much cash does he get?

- **L001** 1.
- **L002** First, we need to find the average grade.
- **L003** To do this, we add up all the grades and divide by the total number of grades.
- **L004** In this case, we have (2+2+2+3+3+3+4+5)/8 = 3.125.
- **L005** 2.
- **L006** Now, we multiply the average grade by $5 to find the cash reward.
- **L007** In this case, 3.125 x $5 = $15.625.
- **L008** 3.
- **L009** However, since we are dealing with money, we need to round the answer to the nearest cent.
- **L010** So, Milo will get $15.63 in cash rewards.

**Checker flags**

- **L004**: `(2+2+2+3+3+3+4+5)/8 = 3.125` states 25/8, recomputed 3

## gsm8k-train-3255

**Question** April went to a concert that has two bands. 2/3 of the audience was there for the second band and 1/3 was there for the first band. 50% of the audience there for the second band is under the age of 30. Of this group, 60% are women and there are 20 men. How many people are at the concert?

- **L001** First, we know that 2/3 of the audience was there for the second band and 1/3 was there for the first band.
- **L002** So, the total number of people at the concert is 2/3 + 1/3 = 1.
- **L003** Next, we know that 50% of the audience there for the second band is under the age of 30.
- **L004** So, the number of people under the age of 30 is 50% of 2/3 of the total audience.
- **L005** To find the number of people under the age of 30, we multiply 50% by 2/3: 50% * 2/3 = 1/3.
- **L006** Now, we know that 60% of the people under the age of 30 are women.
- **L007** So, the number of women under the age of 30 is 60% of 1/3.
- **L008** To find the number of women under the age of 30, we multiply 60% by 1/3: 60% * 1/3 = 2/3.
- **L009** Finally, we know that there are 20 men under the age of 30.
- **L010** So, the number of people under the age of 30 is 2/3 + 20 = 22/3.
- **L011** To find the total number of people at the concert, we add the number of people under the age of 30 to the number of people for the first band: 22/3 + 1/3 = 23/3.
- **L012** Therefore, there are 23/3 people at the concert.

**Checker flags**

- **L005**: `50% * 2/3 = 1` states 1, recomputed 1/3

## gsm8k-train-3331

**Question** Hasan is packing up his apartment because he’s moving across the country for a new job. He needs to ship several boxes to his new home. The movers have asked that Hasan avoid putting more than a certain weight in pounds in any cardboard box. The moving company has helpfully provided Hasan with a digital scale that will alert him if a package is too heavy. Hasan is in the kitchen, and he fills a cardboard box with 38 dinner plates. When he checks the box, the scale reports his box is too heavy. Hasan knows each of his plates weighs 10 ounces. He removes a single plate from the box and checks the movers’ scale again. The scale reports his box is still too heavy. Hasan repeats the process again and again. When he has removed enough plates, the movers’ scale shows the box is now an acceptable weight for shipping. Hasan deduces that each shipping box can hold 20 pounds before the scale says the box is too heavy.  How many plates did Hasan need to remove from the shipping box?

- **L001** <|question_end|>Answer: Step 1: Convert the weight of the plates to pounds.
- **L002** Since each plate weighs 10 ounces, we can convert this to pounds by dividing by 16 (since there are 16 ounces in a pound).
- **L003** So, each plate weighs 10/16 = 0.625 pounds.
- **L004** Step 2: Determine the weight of the plates in the box.
- **L005** Since there are 38 plates in the box, the total weight of the plates is 38 * 0.625 = 23.75 pounds.
- **L006** Step 3: Determine the weight of the box with the plates.
- **L007** Since the movers' scale reports that the box is too heavy, we know that the weight of the box with the plates is greater than 20 pounds.
- **L008** Step 4: Determine the weight of the box without the plates.
- **L009** To find this, we subtract the weight of the plates from the weight of the box with the plates.
- **L010** So, the weight of the box without the plates is 23.75 - 20 = 3.75 pounds.
- **L011** Step 5: Determine the weight of each plate.
- **L012** Since the weight of the box without the plates is 3.75 pounds, and there are 38 plates, the weight of each plate is 3.75 / 38 = 0.097 pounds.
- **L013** Step 6: Determine the number of plates that need to be removed.
- **L014** Since each plate weighs 0.097 pounds, and the movers' scale reports that the box is too heavy, we know that the weight of the box with the plates is greater than 20 pounds.
- **L015** Therefore, we need to remove plates until the weight of the box with the plates is less than or equal to 20 pounds.
- **L016** Step 7: Calculate the number of plates that need to be removed.
- **L017** Since each plate weighs 0.097 pounds, we can divide 20 by 0.097 to

**Checker flags**

- **L012**: `3.75 / 38 = 0.097` states 97/1000, recomputed 15/152

## gsm8k-train-3344

**Question** A jar on the family's counter contains change they've been saving a trip to the ice cream shop. There are 123 pennies, 85 nickels, 35 dimes, and a number of quarters. All five family members get a double scoop, which costs $3 each. After the trip, they have 48 cents left over. How many quarters were in the jar?

- **L001** 1.
- **L002** First, we need to find the total amount of money in the jar.
- **L003** We can do this by multiplying the number of each coin by its value and adding them together.
- **L004** So, 123 pennies would be 123 x $0.01 = $1.23, 85 nickels would be 85 x $0.05 = $4.25, 35 dimes would be 35 x $0.10 = $3.50, and the number of quarters would be x.
- **L005** 2.
- **L006** Next, we need to subtract the cost of the double scoops from the total amount of money in the jar.
- **L007** This will give us the remaining amount of money after the trip.
- **L008** So, $1.23 + $4.25 + $3.50 + x - ($3 x 5) = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.

**Checker flags**

- **L008**: `($3 x 5) = $1.23` states 123/100, recomputed 15; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1.23` states 123/100, recomputed -29/4; `$4.25 + $3.50 - $15 = $1` states 1, recomputed -29/4

## gsm8k-train-3520

**Question** Haley is getting ready to watch a comet fly over her house. She spends two hours shopping for a telescope, half an hour getting everything set up in the backyard, three times the setup time making snacks, and 20 minutes watching the comet. What percentage of the total time she spent on all those activities was spent watching the comet, rounded to the nearest percent?

- **L001** 1.
- **L002** Haley spent two hours shopping for a telescope.
- **L003** 2.
- **L004** She spent half an hour getting everything set up in the backyard.
- **L005** 3.
- **L006** She spent three times the setup time making snacks, which is 3 x 0.5 = 1.5 hours.
- **L007** 4.
- **L008** She spent 20 minutes watching the comet, which is 20/60 = 1/3 of an hour.
- **L009** 5.
- **L010** To find the total time spent, we add all the hours: 2 + 0.5 + 1.5 + 1/3 = 4.5 hours.
- **L011** 6.
- **L012** To find the percentage of time spent watching the comet, we divide the time spent watching the comet (1/3 of an hour) by the total time spent (4.5 hours) and multiply by 100.
- **L013** 7. 1/3 ÷ 4.5 = 0.2222, which is approximately 0.22.
- **L014** 8.
- **L015** To round to the nearest percent, we multiply 0.22 by 100, which is 22%.
- **L016** 9.
- **L017** Therefore, Haley spent 22% of the total time she spent on all those activities watching the comet.

**Checker flags**

- **L008**: `20/60 = 1` states 1, recomputed 1/3

## gsm8k-train-3606

**Question** In a school with 800 students, 5/8 of the students are girls. Seven-tenths of the girls and two-fifths of the boys are in the primary grades, while the rest are middle schoolers. How many middle schoolers are there?

- **L001** To find the number of middle schoolers, we need to subtract the number of primary grade students from the total number of students.
- **L002** Given:
- **L003** Total number of students = 800
- **L004** Number of girls = (5/8) * 800 = 500
- **L005** Number of boys = 800 - 500 = 300
- **L006** Number of primary grade students = (7/10) * 500 + (2/5) * 300 = 350 + 120 = 470
- **L007** Number of middle schoolers = Total number of students - Number of primary grade students

**Checker flags**

- **L006**: `(7/10) * 500 + (2/5) * 300 = 350` states 350, recomputed 470

## gsm8k-train-3770

**Question** Matthias has 40 soccer balls and 15 basketballs. 30 soccer balls and 7 basketballs have a hole in them. How many balls in total does Matthias have without holes in them?

- **L001** Step 1: We know that Matthias has 40 soccer balls and 15 basketballs.
- **L002** Step 2: We also know that 30 soccer balls and 7 basketballs have a hole in them.
- **L003** Step 3: To find the total number of balls without holes, we need to subtract the number of balls with holes from the total number of balls.
- **L004** Step 4: So, the total number of balls without holes is (40 - 30) + (15 - 7) = 10 + 8 = 18.
- **L005** Therefore, Matthias has 18 balls without holes in them.

**Checker flags**

- **L004**: `(40 - 30) + (15 - 7) = 10` states 10, recomputed 18

## gsm8k-train-3930

**Question** Jonsey is awake for 2/3 of the day and spends 1/2 her time awake playing outside and the rest inside. Her brother, Riley, is awake for 3/4 of the day and spends 1/3 of his day outside and the rest inside. How much time, on average, do they spend inside?

- **L001** First, we need to find the total time Jonsey spends inside.
- **L002** Since she is awake for 2/3 of the day, she spends 1/2 of that time inside.
- **L003** 2/3 * 1/2 = 2/6 = 1/3
- **L004** So, Jonsey spends 1/3 of the day inside.
- **L005** Next, let's find the total time Riley spends inside.
- **L006** Since he is awake for 3/4 of the day, he spends 1/3 of that time inside.
- **L007** 3/4 * 1/3 = 3/12 = 1/4
- **L008** So, Riley spends 1/4 of the day inside.
- **L009** To find the average time they spend inside, we need to add the time Jonsey spends inside and the time Riley spends inside, and then divide by 2.
- **L010** (1/3 + 1/4) / 2 = (4/12 + 3/12) / 2 = 7/12 / 2 = 7/24
- **L011** Therefore, on average, they spend 7/24 of the day inside.

**Checker flags**

- **L003**: `2/3 * 1/2 = 2` states 2, recomputed 1/3
- **L007**: `3/4 * 1/3 = 3` states 3, recomputed 1/4

## gsm8k-train-4018

**Question** Two friends, Hubert and Ian, are planning to have a pizza party. One box of pizza is worth $14, and a can of soda is worth $1.80. Hubert orders eight boxes of pizza and ten cans of soda. Ian buys ten boxes of pizza and fifteen cans of soda. How much do they spend in all?

- **L001** First, we need to calculate the cost of Hubert's order.
- **L002** He orders eight boxes of pizza, which is 8 * $14 = $112.
- **L003** He also orders ten cans of soda, which is 10 * $1.80 = $18.
- **L004** Next, we calculate the cost of Ian's order.
- **L005** He orders ten boxes of pizza, which is 10 * $14 = $140.
- **L006** He also orders fifteen cans of soda, which is 15 * $1.80 = $27.
- **L007** Finally, we add up the costs of both orders to find the total amount spent. $112 + $18 + $140 + $27 = $315.
- **L008** Therefore, Hubert and Ian spend a total of $315.

**Checker flags**

- **L007**: `$112 + $18 + $140 + $27 = $315` states 315, recomputed 297

## gsm8k-train-4079

**Question** Clare's mother gave her $47 to go to the store. Clare bought 4 loaves of bread and 2 cartons of milk. Each loaf of bread cost $2 and each carton of milk cost $2. How much money does Clare have left?

- **L001** First, we need to calculate the total cost of the bread.
- **L002** Since each loaf of bread costs $2 and Clare bought 4 loaves, the total cost of the bread is 2 * 4 = $8.
- **L003** Next, we need to calculate the total cost of the milk.
- **L004** Since each carton of milk costs $2 and Clare bought 2 cartons, the total cost of the milk is 2 * 2 = $4.
- **L005** To find out how much money Clare has left, we need to subtract the total cost of the bread and the total cost of the milk from the amount of money her mother gave her.
- **L006** So, $47 - $8 - $4 = $37.
- **L007** Therefore, Clare has $37 left.

**Checker flags**

- **L006**: `$47 - $8 - $4 = $37` states 37, recomputed 35

## gsm8k-train-4776

**Question** Next year, there will be twice as many people going to the fair as are going this year, and the number of people who went to the fair last year was 200 less than those going next year. If the number of people going to the fair this year is 600, calculate the number of people at the fair in the three years.

- **L001** Step 1: Let's represent the number of people going to the fair this year as x.
- **L002** Step 2: Next year, there will be twice as many people going to the fair as are going this year.
- **L003** So, the number of people going to the fair next year will be 2x.
- **L004** Step 3: The number of people who went to the fair last year was 200 less than those going next year.
- **L005** So, the number of people who went to the fair last year will be 2x - 200.
- **L006** Step 4: The total number of people at the fair in the three years will be the sum of the number of people going to the fair this year, next year, and last year.
- **L007** So, the total number of people at the fair in the three years will be x + 2x + (2x - 200).
- **L008** Step 5: Simplifying the expression, we get 5x - 200.
- **L009** Step 6: We know that the number of people going to the fair this year is 600.
- **L010** So, we can substitute x = 600 into the expression 5x - 200.
- **L011** Step 7: 5(600) - 200 = 3000 - 200 = 2800.
- **L012** Step 8: Therefore, the number of people at the fair in the three years will be 2800.

**Checker flags**

- **L011**: `(600) - 200 = 3000` states 3000, recomputed 400

## gsm8k-train-4900

**Question** When you take Hiram's age and then add 12, you get 4 less than twice Allyson's age. If Hiram is 40 years old, how old is Allyson?

- **L001** <|question_end|>Answer: Step 1: Let's represent Allyson's age as x.
- **L002** Step 2: According to the problem, Hiram's age is 40, so we can write the equation as 40 + 12 = 2x - 4.
- **L003** Step 3: Simplifying the equation, we get 52 = 2x - 4.
- **L004** Step 4: Adding 4 to both sides, we get 56 = 2x.
- **L005** Step 5: Dividing both sides by 2, we get x = 28.
- **L006** Step 6: Therefore, Allyson is 28 years old.

**Checker flags**

- **L002**: `40 + 12 = 2` states 2, recomputed 52

## gsm8k-train-4907

**Question** Daleyza won a house construction project that involved the construction of three houses with several units. The first building was designed to have 4000 units, the second building 2/5 times as many units as the first building, and the third building was to have 20% more units than the second building. How many units were Daleyza contracted to build?

- **L001** Step 1: The first building has 4000 units.
- **L002** Step 2: The second building has 2/5 times as many units as the first building, which is 2/5 * 4000 = 1600 units.
- **L003** Step 3: The third building has 20% more units than the second building, which is 1600 + 20% of 1600 = 1600 + 320 = 1920 units.
- **L004** Therefore, Daleyza was contracted to build a total of 4000 + 1600 + 1920 = 6400 units.

**Checker flags**

- **L004**: `4000 + 1600 + 1920 = 6400` states 6400, recomputed 7520

## gsm8k-train-4932

**Question** A movie theater charges $5 for matinee tickets, $7 for evening tickets, and $10 for opening night tickets. A bucket of popcorn costs $10. On Friday, they had 32 matinee customers, 40 evening customers, and 58 customers for an opening night showing of a movie. If half the customers bought popcorn, how much money in dollars did the theater make on Friday night?

- **L001** First, we need to calculate the total revenue from matinee tickets: 32 customers * $5 per ticket = $160.
- **L002** Next, we calculate the total revenue from evening tickets: 40 customers * $7 per ticket = $280.
- **L003** Then, we calculate the total revenue from opening night tickets: 58 customers * $10 per ticket = $580.
- **L004** Now, we need to calculate the total revenue from popcorn: (32 + 40 + 58) customers * $10 per bucket = $1,180.
- **L005** Finally, we add up all the revenues to find the total amount of money the theater made on Friday night: $160 + $280 + $580 + $1,180 = $2,380.
- **L006** Therefore, the theater made $2,380 on Friday night.

**Checker flags**

- **L005**: `$160 + $280 + $580 + $1,180 = $2,380` states 2380, recomputed 2200

## gsm8k-train-5373

**Question** Jim’s bi-weekly gross pay is $1120.  He automatically has 25% of his paycheck go into his retirement account.  They also take $100.00 out of each paycheck for taxes.  After money is taken out for retirement and taxes, how much money will be on Jim’s paycheck?

- **L001** 1.
- **L002** Calculate the amount of money that goes into Jim's retirement account:
- **L003** - 25% of $1120 = 0.25 * $1120 = $280
- **L004** 2.
- **L005** Calculate the amount of money that goes towards taxes:
- **L006** - $100.00
- **L007** 3.
- **L008** Subtract the retirement account contribution and tax amount from Jim's gross pay:
- **L009** - $1120 - $280 - $100 = $720
- **L010** Therefore, there will be $720 on Jim's paycheck.

**Checker flags**

- **L009**: `$1120 - $280 - $100 = $720` states 720, recomputed 740

## gsm8k-train-5634

**Question** An author of a book got 6% of the total sales of the paper cover version of his books and 12% of the total sales of the hardcover version. If 32,000 copies of the paper cover version were sold at $0.20 each and 15,000 copies of the hardcover version were sold at $0.40 each, how much did the author earn?

- **L001** Step 1: Calculate the total sales of the paper cover version.
- **L002** 32,000 copies x $0.20 = $6,400
- **L003** Step 2: Calculate the total sales of the hardcover version.
- **L004** 15,000 copies x $0.40 = $6,000
- **L005** Step 3: Calculate the total sales of both versions.
- **L006** $6,400 + $6,000 = $12,400
- **L007** Step 4: Calculate the total earnings of the author.
- **L008** 6% of $12,400 = $7,440
- **L009** 12% of $12,400 = $1,488
- **L010** Step 5: Add the earnings from both versions.
- **L011** $7,440 + $1,488 = $9,832
- **L012** Therefore, the author earned $9,832.

**Checker flags**

- **L011**: `$7,440 + $1,488 = $9,832` states 9832, recomputed 8928

## gsm8k-train-5693

**Question** Kim loves to knit sweaters and can knit as many as 10 sweaters in a day if she gets the time. On a particular week, she knit 8 sweaters on Monday, 2 more sweaters on Tuesday than on Monday, 4 fewer sweaters on both Wednesday and Thursday than on Tuesday, and half the number of sweaters she had knit on Monday on Friday. Calculate the total number of sweaters she knit that week.

- **L001** - On Monday, Kim knitted 8 sweaters.
- **L002** - On Tuesday, she knitted 2 more sweaters than on Monday, so she knitted 8 + 2 = 10 sweaters.
- **L003** - On Wednesday, she knitted 4 fewer sweaters than on Tuesday, so she knitted 10 - 4 = 6 sweaters.
- **L004** - On Thursday, she knitted 4 fewer sweaters than on Tuesday, so she knitted 10 - 4 = 6 sweaters.
- **L005** - On Friday, she knitted half the number of sweaters she had knitted on Monday, so she knitted 8 / 2 = 4 sweaters.
- **L006** To find the total number of sweaters she knitted that week, we add up the number of sweaters she knitted each day: 8 + 10 + 6 + 6 + 4 = 32 sweaters.
- **L007** Therefore, Kim knitted a total of 32 sweaters that week.

**Checker flags**

- **L006**: `8 + 10 + 6 + 6 + 4 = 32` states 32, recomputed 34

## gsm8k-train-5806

**Question** Dylan filled his glass with ice cubes before he poured his soda into it. He counted and there were 8 ice cubes in his glass. Later when he prepares a pitcher of lemonade he puts two times as many ice cubes in the pitcher. Then it is time to refill the ice cube trays which have 12 spaces each for ice cubes. How many trays does Dylan need to fill if he used exactly all the ice they had in them?

- **L001** Step 1: Dylan counted 8 ice cubes in his glass.
- **L002** Step 2: When he prepares a pitcher of lemonade, he puts two times as many ice cubes in the pitcher.
- **L003** Step 3: This means he puts 2 x 8 = 16 ice cubes in the pitcher.
- **L004** Step 4: The ice cube trays have 12 spaces each for ice cubes.
- **L005** Step 5: To find out how many trays Dylan needs to fill, we divide the total number of ice cubes (16) by the number of spaces in each tray (12).
- **L006** Step 6: 16 ÷ 12 = 1.33.
- **L007** Step 7: Since we cannot have a fraction of a tray, we round up to the nearest whole number.
- **L008** Step 8: Therefore, Dylan needs 2 trays to fill if he used exactly all the ice they had in them.

**Checker flags**

- **L006**: `16 ÷ 12 = 1.33` states 133/100, recomputed 4/3

## gsm8k-train-6040

**Question** Jack and Rose want to start a dog-walking business after school. They made 1,236 flyers to hand out around their neighborhood. Jack handed 120 flyers while Rose handed 320 flyers. How many flyers are left to be handed out around?

- **L001** 1.
- **L002** First, we need to find the total number of flyers handed out by Jack and Rose.
- **L003** Jack handed 120 flyers and Rose handed 320 flyers, so the total is 120 + 320 = 440 flyers.
- **L004** 2.
- **L005** Next, we need to subtract the total number of flyers handed out from the total number of flyers made. 1,236 flyers were made and 440 flyers were handed out, so the remaining flyers are 1,236 - 440 = 876 flyers.
- **L006** 3.
- **L007** Therefore, there are 876 flyers left to be handed out around.

**Checker flags**

- **L005**: `1,236 - 440 = 876` states 876, recomputed 796

## gsm8k-train-6161

**Question** Jermaine, Terrence, and Emilee earn a total of $90. Jermaine earns $5 more than Terrence in a month. If Terrence earns $30, how much does Emilee earn?

- **L001** Step 1: Let's assume that Jermaine earns x dollars.
- **L002** Step 2: Since Jermaine earns $5 more than Terrence, we can say that Terrence earns (x - 5) dollars.
- **L003** Step 3: We know that the total earnings of Jermaine, Terrence, and Emilee is $90.
- **L004** So, we can write the equation: x + (x - 5) + Emilee's earnings = 90.
- **L005** Step 4: Simplifying the equation, we get 2x - 5 + Emilee's earnings = 90.
- **L006** Step 5: Now, let's substitute the given value of Terrence's earnings, which is $30, into the equation: 2(30) - 5 + Emilee's earnings = 90.
- **L007** Step 6: Simplifying further, we get 60 - 5 + Emilee's earnings = 90.
- **L008** Step 7: Combining like terms, we have Emilee's earnings = 90 - 60 + 5 = 25.
- **L009** Therefore, Emilee earns $25.

**Checker flags**

- **L008**: `90 - 60 + 5 = 25` states 25, recomputed 35

## gsm8k-train-6253

**Question** Dan can get to the center of a lollipop in 58 licks.  Micheal does it in 63 licks.  Sam & David each take 70 licks to get to the center of a lollipop while Lance only needs 39 licks.  What is the average amount of licks it takes to get to the center of a lollipop?

- **L001** To find the average amount of licks it takes to get to the center of a lollipop, we need to add up the number of licks it takes for each person and divide it by the total number of people.
- **L002** Dan takes 58 licks, Michael takes 63 licks, Sam takes 70 licks, and David takes 70 licks.
- **L003** To find the total number of licks, we add up the number of licks for each person: 58 + 63 + 70 + 70 = 281.
- **L004** Since there are 4 people, we divide the total number of licks by 4: 281 ÷ 4 = 70.25.
- **L005** Therefore, the average amount of licks it takes to get to the center of a lollipop is 70.25.

**Checker flags**

- **L003**: `58 + 63 + 70 + 70 = 281` states 281, recomputed 261

## gsm8k-train-6437

**Question** A factory uses robots to manufacture batteries. For each battery that is made, it takes a robot 6 minutes to gather the materials for the battery and 9 minutes to create the battery. If the factory has 10 robots working on batteries at the same time, how many batteries can the robots manufacture in 5 hours?

- **L001** Step 1: Calculate the time it takes for one robot to manufacture a battery.
- **L002** The time it takes for one robot to gather the materials is 6 minutes.
- **L003** The time it takes for one robot to create the battery is 9 minutes.
- **L004** So, the total time for one robot to manufacture a battery is 6 + 9 = 15 minutes.
- **L005** Step 2: Calculate the number of batteries one robot can manufacture in one hour.
- **L006** There are 60 minutes in one hour.
- **L007** So, the number of batteries one robot can manufacture in one hour is 60 / 15 = 4 batteries.
- **L008** Step 3: Calculate the number of batteries one robot can manufacture in one day.
- **L009** There are 24 hours in one day.
- **L010** So, the number of batteries one robot can manufacture in one day is 4 x 24 = 96 batteries.
- **L011** Step 4: Calculate the number of batteries one robot can manufacture in one week.
- **L012** There are 7 days in one week.
- **L013** So, the number of batteries one robot can manufacture in one week is 96 x 7 = 672 batteries.
- **L014** Step 5: Calculate the number of batteries all 10 robots can manufacture in one week.
- **L015** Since there are 10 robots, the number of batteries all 10 robots can manufacture in one week is 672 x 10 = 6720 batteries.
- **L016** Step 6: Calculate the number of batteries all 10 robots can manufacture in one month.
- **L017** There are 4 weeks in one month.
- **L018** So, the number of batteries all 10 robots can manufacture in one month is 6720 x 4 = 26,880 batteries.
- **L019** Step 7: Calculate the number of batteries all 10 robots can manufacture in one year.
- **L020** There are 12 months in one year.
- **L021** So, the number of batteries all 10 robots can manufacture in one year is 26,880 x 12 = 320,160 batteries.

**Checker flags**

- **L021**: `26,880 x 12 = 320,160` states 320160, recomputed 322560

## gsm8k-train-6557

**Question** A fisherman catches 3 types of fish in his net.  There are 32 bass, 1/4 as many trout as bass, and double the number of blue gill as bass.  How many fish did the fisherman catch total?

- **L001** <|question_end|>Solution:
- **L002** Question 1:
- **L003** Total number of apples = 3 * 5 = 15
- **L004** Total number of oranges = 2 * 5 = 10
- **L005** Total number of fruits = 15 + 10 = 25
- **L006** Question 2:
- **L007** Total number of apples = 3 * 5 = 15
- **L008** Total number of oranges = 2 * 5 = 10
- **L009** Total number of fruits = 15 + 10 = 25
- **L010** Question 3:
- **L011** Total number of bass = 32
- **L012** Total number of trout = 1/4 * 32 = 8
- **L013** Total number of blue gill = 2 * 32 = 64
- **L014** Total number of fish = 32 + 8 + 64 = 96
- **L015** <|endofgeneration|>

**Checker flags**

- **L014**: `32 + 8 + 64 = 96` states 96, recomputed 104

## gsm8k-train-6895

**Question** John and James decided to have a dance-off.  John danced for 3 hours and then another 5 hours after taking a 1-hour break.  James danced the whole time John was dancing and resting, and then another 1/3 times more hours.  How long was their combined dancing time without including  John's break time?

- **L001** First, we need to find out how long John danced without the break.
- **L002** He danced for 3 hours and then another 5 hours, so he danced for 3 + 5 = 8 hours.
- **L003** Next, we need to find out how long James danced.
- **L004** James danced the whole time John was dancing and resting, so he danced for 8 hours.
- **L005** Finally, we need to find out how long James danced after John's break.
- **L006** James danced for 1/3 times more hours, so he danced for 8 + (1/3 * 8) = 8 + 8/3 = 8 + 2 2/3 = 10 2/3 hours.
- **L007** To find the combined dancing time without including John's break time, we add John's dancing time and James' dancing time: 8 + 10 2/3 = 18 2/3 hours.
- **L008** Therefore, their combined dancing time without including John's break time is 18 2/3 hours.

**Checker flags**

- **L006**: `8 + (1/3 * 8) = 8` states 8, recomputed 32/3; `8/3 = 8` states 8, recomputed 8/3; `2/3 = 10` states 10, recomputed 2/3
- **L007**: `2/3 = 18` states 18, recomputed 2/3

## gsm8k-train-6912

**Question** Sam is stocking up on canned tuna. He got 9 cans at the supermarket, and had 5 coupons for 25 cents off a single can per coupon. He paid $20 and got $5.50 in change. How many cents does a can of tuna cost?

- **L001** Step 1: Calculate the total amount of money Sam paid for the cans of tuna.
- **L002** He paid $20 and got $5.50 in change, so the total amount he paid is $20 + $5.50 = $25.50.
- **L003** Step 2: Calculate the total amount of money Sam saved with the coupons.
- **L004** He had 5 coupons for 25 cents off a single can, so the total amount of money he saved is 5 * $0.25 = $1.25.
- **L005** Step 3: Calculate the total cost of the cans of tuna.
- **L006** The total cost of the cans of tuna is the total amount Sam paid minus the total amount he saved, which is $25.50 - $1.25 = $24.25.
- **L007** Step 4: Calculate the cost of a single can of tuna.
- **L008** To find the cost of a single can of tuna, we divide the total cost by the number of cans.
- **L009** Since Sam got 9 cans, the cost of a single can is $24.25 / 9 = $2.78 (rounded to the nearest cent).
- **L010** Therefore, a can of tuna costs approximately $2.78.

**Checker flags**

- **L009**: `$24.25 / 9 = $2.78` states 139/50, recomputed 97/36

## gsm8k-train-7025

**Question** Voldemort had his dinner and ate a piece of cake that has 110 calories. He also ate 1 pack of chips that contained 310 calories and drank a 500 ml bottle of coke that has 215 calories. His caloric intake for breakfast and lunch is 560 and 780 calories, respectively. If he has a 2500 calorie intake limit per day, how many calories can he still take?

- **L001** 1.
- **L002** First, we need to calculate the total calories Voldemort consumed for dinner.
- **L003** - He ate a piece of cake with 110 calories.
- **L004** - He also ate 1 pack of chips with 310 calories.
- **L005** - He drank a 500 ml bottle of coke with 215 calories.
- **L006** - His total calories for dinner is 110 + 310 + 215 = 635 calories.
- **L007** 2.
- **L008** Next, we need to calculate the total calories Voldemort consumed for breakfast and lunch.
- **L009** - He had 560 calories for breakfast.
- **L010** - He had 780 calories for lunch.
- **L011** - His total calories for breakfast and lunch is 560 + 780 = 1340 calories.
- **L012** 3.
- **L013** Now, we can calculate the total calories Voldemort consumed in a day.
- **L014** - His total calories for dinner is 635 calories.
- **L015** - His total calories for breakfast and lunch is 1340 calories.
- **L016** - His total calories for the day is 635 + 1340 = 1885 calories.
- **L017** 4.
- **L018** Finally, we can calculate the remaining calories Voldemort can take.
- **L019** - His daily calorie intake limit is 2500 calories.
- **L020** - His total calories for the day is 1885 calories.
- **L021** - His remaining calories is 2500 - 1885 = 615 calories.
- **L022** Therefore, Voldemort can still take 615 calories.

**Checker flags**

- **L016**: `635 + 1340 = 1885` states 1885, recomputed 1975
