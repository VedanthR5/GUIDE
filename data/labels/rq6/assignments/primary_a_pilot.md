# GSM8K first-error review

Independent human review. Use the instructions in `../README.md`. Solve each question independently. Do not consult model judgments, checker flags, scorer outputs, or the other reader's labels.

## gsm8k-dev-4067

A group of 5 children are taken to an amusement park. Only 3 of them were daring enough to get on the Ferris wheel which cost $5 per child. Everyone had a go at the merry-go-round (at $3 per child). On their way home, they bought 2 cones of ice cream each (each cone cost $8). How much did they spend altogether?

~~~text
L001  1.
L002  The cost of the Ferris wheel ride is $5 per child, and 3 children went on it.
L003  So, the total cost of the Ferris wheel ride is 3 * $5 = $15.
L004  2.
L005  The cost of the merry-go-round ride is $3 per child, and 5 children went on it.
L006  So, the total cost of the merry-go-round ride is 5 * $3 = $15.
L007  3.
L008  The cost of 2 cones of ice cream is $8 per cone, and they bought 2 cones each.
L009  So, the total cost of the ice cream is 2 * 2 * $8 = $32.
L010  4.
L011  To find the total cost, we add the cost of the Ferris wheel ride, the cost of the merry-go-round ride, and the cost of the ice cream.
L012  So, the total cost is $15 + $15 + $32 = $62.
L013  Therefore, they spent $62 altogether.
~~~

## gsm8k-dev-332

Dorothy earns $60000 a year from her work. She needs to pay 18% of this amount in taxes. How much money will she have left after she pays the taxes?

~~~text
L001  Step 1: Calculate the amount of tax Dorothy needs to pay.
L002  Tax amount = 18% of $60000 = 0.18 * $60000 = $10800
L003  Step 2: Subtract the tax amount from Dorothy's annual earnings to find out how much money she will have left.
L004  Money left after taxes = $60000 - $10800 = $48000
L005  Therefore, Dorothy will have $48000 left after she pays the taxes.
~~~

## gsm8k-dev-1085

Lily is going abroad on vacation with her family. Each of her 4 siblings is bringing 2 suitcases, and her parents are bringing 3 suitcases. Lily decides that there is already too much luggage and she won't be bringing any. How many suitcases is the entire family bringing on vacation?

~~~text
L001  - Each of Lily's 4 siblings is bringing 2 suitcases, so that's 4 x 2 = 8 suitcases.
L002  - Her parents are bringing 3 suitcases.
L003  - Lily is not bringing any suitcases.
L004  - So, the entire family is bringing 8 + 3 + 0 = 11 suitcases.
~~~

## gsm8k-dev-4607

Jim reads at a rate of 40 pages an hour.  He reads a total of 600 pages per week.  He increases his reading speed to 150% of its former speed but reads 4 hours less per week.  How many pages does he read a week now?

~~~text
L001  Let's assume Jim reads x pages per hour.
L002  So, his reading speed is 40x pages per week.
L003  According to the question, his reading speed increases to 150% of its former speed, which means his new reading speed is 1.5 * 40x = 60x pages per week.
L004  He reads 4 hours less per week, so his new reading time is (7 - 4) = 3 hours per week.
L005  We can set up the equation:
L006  60x = 600
L007  To solve for x, we divide both sides of the equation by 60:
L008  x = 600 / 60 = 10
L009  So, Jim reads 10 pages per hour.
L010  To find out how many pages he reads per week now, we multiply his new reading speed by his new reading time:
L011  10 * 3 = 30
L012  Therefore, Jim reads 30 pages per week now.
~~~

## gsm8k-dev-1887

On his calculator, August had solved a math problem with an answer of 600. The following math problem had an answer twice as big as the answer of the first math problem, and the third math problem had an answer 400 less than the combined total answers of the first and the second math problems. What's the total of August's answers from solving the three math problems on his calculator?

~~~text
L001  Step 1: Let's represent the first math problem's answer as x.
L002  Step 2: The second math problem's answer is twice as big as the first math problem's answer, so it is 2x.
L003  Step 3: The third math problem's answer is 400 less than the combined total of the first and second math problems, so it is (x + 2x) - 400.
L004  Step 4: The total of August's answers is the sum of the first, second, and third math problems, which is x + 2x + (x + 2x) - 400.
L005  Step 5: Simplifying the expression, we get 6x - 400.
L006  Step 6: We know that the answer to the first math problem is 600, so we can substitute x with 600 in the expression.
L007  Step 7: 6(600) - 400 = 3600 - 400 = 3200.
L008  Step 8: Therefore, the total of August's answers is 3200.
~~~

## gsm8k-dev-2945

Polly and Peter play chess. Polly takes an average of 28 seconds per move, while Peter takes an average of 40 seconds per move. The match ends after 30 moves. How many minutes did the match last?

~~~text
L001  1.
L002  Polly takes 28 seconds per move, so in 30 moves, she would take 28 * 30 = 840 seconds.
L003  2.
L004  Peter takes 40 seconds per move, so in 30 moves, he would take 40 * 30 = 1200 seconds.
L005  3.
L006  The total time taken by Polly and Peter is 840 + 1200 = 2040 seconds.
L007  4.
L008  To convert seconds to minutes, we divide 2040 by 60, which gives us 33.33 minutes.
L009  Therefore, the match lasted approximately 33.33 minutes.
~~~

## gsm8k-dev-5629

1/3 of the townspeople have received the full COVID vaccine. 1/3 are immune because they already recovered from COVID. If 1/6 of the townspeople are both vaccinated and already had COVID, what percent of the town is immune in some way?

~~~text
L001  Step 1: First, we need to find the total number of townspeople who are immune in some way.
L002  To do this, we need to add the number of people who are vaccinated and the number of people who have already had COVID.
L003  Step 2: We know that 1/3 of the townspeople have received the full COVID vaccine.
L004  This means that 1/3 of the town is immune because of the vaccine.
L005  Step 3: We also know that 1/3 of the townspeople are immune because they have already had COVID.
L006  This means that 1/3 of the town is immune because of their previous infection.
L007  Step 4: Now, we need to find the number of townspeople who are both vaccinated and have already had COVID.
L008  We know that 1/6 of the town is in this category.
L009  Step 5: To find the total number of townspeople who are immune in some way, we need to add the number of people who are vaccinated, the number of people who have already had COVID, and the number of people who are both vaccinated and have already had COVID.
L010  Step 6: Let's add up the numbers: 1/3 + 1/3 + 1/6 = 2/3 + 1/6 = 4/6 + 1/6 = 5/6.
L011  Step 7: To find the percentage, we need to multiply the fraction by 100.
L012  So, 5/6 * 100 = 83.33%.
L013  Step 8: Therefore, 83.33% of the town is immune in some way.
~~~

## gsm8k-dev-4155

Emmy has a collection of 14 iPods. She loses 6 out of the 14 she had but she still has twice as many as Rosa. How many iPods does Emmy and Rosa have together?

~~~text
L001  Step 1: Emmy starts with 14 iPods.
L002  Step 2: She loses 6 iPods, so she now has 14 - 6 = 8 iPods.
L003  Step 3: We know that Emmy has twice as many iPods as Rosa.
L004  Step 4: Let's assume Rosa has x iPods.
L005  Step 5: Since Emmy has twice as many iPods as Rosa, Emmy has 2x iPods.
L006  Step 6: We can set up an equation: 2x = 8.
L007  Step 7: Solving the equation, we find that x = 4.
L008  Step 8: Therefore, Rosa has 4 iPods and Emmy has 2 * 4 = 8 iPods.
L009  Step 9: Together, they have 4 + 8 = 12 iPods.
~~~

## gsm8k-dev-3233

Parker wants to find out what the average percentage of kernels that pop in a bag is. In the first bag he makes, 60 kernels pop and the bag has 75 kernels. In the second bag, 42 kernels pop and there are 50 in the bag. In the final bag, 82 kernels pop and the bag has 100 kernels.

~~~text
L001  - In the first bag, 60 kernels pop out of 75 kernels, so the percentage of kernels that pop is (60/75) * 100 = 80%.
L002  - In the second bag, 42 kernels pop out of 50 kernels, so the percentage of kernels that pop is (42/50) * 100 = 84%.
L003  - In the final bag, 82 kernels pop out of 100 kernels, so the percentage of kernels that pop is (82/100) * 100 = 82%.
L004  To find the average percentage of kernels that pop, we add up the percentages from each bag and divide by the number of bags:
L005  (80% + 84% + 82%) / 3 = 82.67%.
L006  Therefore, the average percentage of kernels that pop in the bags is 82.67%.
~~~

## gsm8k-dev-5486

Half of all the people in Nantucket will attend a planned meeting for a bowl game. There are 300 people in Nantucket, and the number of males going to the meeting is twice the number of females. How many females are going to the meeting?

~~~text
L001  Step 1: Let's assume the number of females going to the meeting is x.
L002  Step 2: Since the number of males going to the meeting is twice the number of females, the number of males going to the meeting is 2x.
L003  Step 3: The total number of people going to the meeting is the sum of the number of males and the number of females, which is 2x + x = 300.
L004  Step 4: Simplifying the equation, we have 3x = 300.
L005  Step 5: Dividing both sides of the equation by 3, we get x = 100.
L006  Step 6: Therefore, there are 100 females going to the meeting.
~~~

## gsm8k-dev-3468

Big Joe is the tallest player on the basketball team.  He is one foot taller than Ben, who is one foot taller than Larry, who is one foot taller than Frank, who is half a foot taller than Pepe.  If Pepe is 4 feet six inches tall, how tall is Big Joe, in feet?

~~~text
L001  <|question_end|>Solution:
L002  Question 1:
L003  The total number of students in the class is 20 + 15 + 10 = 45.
L004  The number of students who like to read is 20 + 15 = 35.
L005  The number of students who like to read and play video games is 20 + 15 = 35.
L006  The number of students who like to read but not play video games is 20 + 15 = 35.
L007  The number of students who like to play video games but not read is 15 + 10 = 25.
L008  The number of students who like to play video games and read is 20 + 15 = 35.
L009  The number of students who like to play video games and not read is 15 + 10 = 25.
L010  The number of students who like to play video games and read and not play video games is 20 + 15 = 35.
L011  The number of students who like to play video games and read and not play video games is 15 + 10 = 25.
L012  The number of students who like to play video games and read and not play video games is 20 + 15 = 35.
L013  The number of students who like to play video games and read and not play video games is 15 + 10 = 25.
L014  The number of students who like to play video games and read and not play video games is 20 + 15 = 35.
L015  The number of students who like to play video games and read and not play video games is 15 + 10 = 25.
L016  The number of students who like to play video games and read and not play video games is 20 + 15 = 35.
L017  The number of students who like to play video games and read and not play video games is 15 + 10 = 25.
L018  The number of students who like to play video games and read and not play video games is 20 + 15 = 35.
L019  The number of students who like
~~~

## gsm8k-dev-6755

Alexander draws 9 pictures for an exhibition at a gallery. 5 new galleries also want Alexander to draw for them, so he draws pictures for their exhibitions too. Each of these new galleries receives the same amount of pictures. For each picture, Alexander needs 4 pencils. For each exhibition, he needs another 2 pencils for signing his signature on the pictures. If Alexander uses 88 pencils on drawing and signing his pictures for all of the exhibitions, how many paintings are at each of the 5 new galleries?

~~~text
L001  Step 1: Alexander draws 9 pictures for the first gallery.
L002  Step 2: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L003  Step 3: Alexander draws 9 pictures for the second gallery.
L004  Step 4: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L005  Step 5: Alexander draws 9 pictures for the third gallery.
L006  Step 6: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L007  Step 7: Alexander draws 9 pictures for the fourth gallery.
L008  Step 8: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L009  Step 9: Alexander draws 9 pictures for the fifth gallery.
L010  Step 10: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L011  Step 11: Alexander draws 9 pictures for the sixth gallery.
L012  Step 12: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L013  Step 13: Alexander draws 9 pictures for the seventh gallery.
L014  Step 14: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L015  Step 15: Alexander draws 9 pictures for the eighth gallery.
L016  Step 16: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L017  Step 17: Alexander draws 9 pictures for the ninth gallery.
L018  Step 18: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L019  Step 19: Alexander draws 9 pictures for the tenth gallery.
L020  Step 20: Each of the 5 new galleries receives the same amount of pictures, so they also receive 9 pictures.
L021  Step 21: Alexander draws 9 pictures for the eleventh gallery.
~~~

## gsm8k-dev-501

John is very unfit and decides to work up to doing a push-up.  He trains 5 days a week for them and starts with wall push-ups.  He adds 1 rep a day and once he gets to 15 reps he will start training high elevation push-ups. and then low elevation push-ups, and finally floor push-ups.  How many weeks will it take him to get to floor push-ups?

~~~text
L001  1.
L002  John starts with wall push-ups, which is the easiest.
L003  2.
L004  He adds 1 rep a day, so after 5 days he will be able to do 6 reps.
L005  3.
L006  After 5 more days, he will be able to do 7 reps.
L007  4.
L008  After 5 more days, he will be able to do 8 reps.
L009  5.
L010  After 5 more days, he will be able to do 9 reps.
L011  6.
L012  After 5 more days, he will be able to do 10 reps.
L013  7.
L014  After 5 more days, he will be able to do 11 reps.
L015  8.
L016  After 5 more days, he will be able to do 12 reps.
L017  9.
L018  After 5 more days, he will be able to do 13 reps.
L019  10.
L020  After 5 more days, he will be able to do 14 reps.
L021  11.
L022  After 5 more days, he will be able to do 15 reps.
L023  12.
L024  After 5 more days, he will be able to do 16 reps.
L025  13.
L026  After 5 more days, he will be able to do 17 reps.
L027  14.
L028  After 5 more days, he will be able to do 18 reps.
L029  15.
L030  After 5 more days, he will be able to do 19 reps.
L031  16.
L032  After 5 more days, he will be able to do 20 reps.
L033  17.
L034  After 5 more days, he will be able to do 21 reps.
L035  18.
L036  After 5 more days, he will be able to do 22 reps.
L037  19.
L038  After 5 more days, he will be able to do 23 reps.
L039  20.
L040  After 5 more days, he will be able to do 24 reps.
L041  21.
L042  After 5 more days, he will be able to do 25 reps.
L043  22.
L044  After 5 more days, he will be able to do 26 reps.
L045  23.
L046  After 5
~~~

## gsm8k-dev-3465

Wyatt's mother gave him $74 to go to the store. Wyatt bought 5 loaves of bread and 4 cartons of orange juice. Each loaf of bread cost $5 and each carton of orange juice cost $2. How much money does Wyatt have left?

~~~text
L001  First, we need to calculate the total cost of the bread.
L002  Wyatt bought 5 loaves of bread and each loaf cost $5, so the total cost of the bread is 5 * $5 = $25.
L003  Next, we need to calculate the total cost of the orange juice.
L004  Wyatt bought 4 cartons of orange juice and each carton cost $2, so the total cost of the orange juice is 4 * $2 = $8.
L005  To find out how much money Wyatt has left, we need to subtract the total cost of the bread and the total cost of the orange juice from the amount of money Wyatt's mother gave him.
L006  Wyatt's mother gave him $74, so the amount of money Wyatt has left is $74 - $25 - $8 = $37.
L007  Therefore, Wyatt has $37 left.
~~~

## gsm8k-dev-2736

Paul lives in a 5th story apartment.  He makes 3 trips out from and back to his apartment throughout the day each day of a week.  How many feet does he travel vertically in total over the week if each story is 10 feet tall?

~~~text
L001  <|question_end|>Solution:
L002  Question 1:
L003  The total distance Paul travels in one trip is 2 miles + 2 miles = 4 miles.
L004  The total distance Paul travels in one week is 4 miles/trip * 3 trips/day * 5 days/week = 60 miles/week.
L005  Question 2:
L006  The total distance Paul travels in one trip is 2 miles + 2 miles = 4 miles.
L007  The total distance Paul travels in one week is 4 miles/trip * 3 trips/day * 5 days/week = 60 miles/week.
L008  Question 3:
L009  Paul travels 2 miles in one trip.
L010  Paul travels 2 miles in one trip.
L011  Paul travels 2 miles in one trip.
L012  Paul travels 2 miles in one trip.
L013  Paul travels 2 miles in one trip.
L014  Paul travels 2 miles in one trip.
L015  Paul travels 2 miles in one trip.
L016  Paul travels 2 miles in one trip.
L017  Paul travels 2 miles in one trip.
L018  Paul travels 2 miles in one trip.
L019  Paul travels 2 miles in one trip.
L020  Paul travels 2 miles in one trip.
L021  Paul travels 2 miles in one trip.
L022  Paul travels 2 miles in one trip.
L023  Paul travels 2 miles in one trip.
L024  Paul travels 2 miles in one trip.
L025  Paul travels 2 miles in one trip.
L026  Paul travels 2 miles in one trip.
L027  Paul travels 2 miles in one trip.
L028  Paul travels 2 miles in one trip.
L029  Paul travels 2 miles in one trip.
L030  Paul travels 2 miles in one trip.
L031  Paul travels 2 miles in one trip.
L032  Paul travels 2 miles in one trip.
L033  Paul travels 2 miles in one trip.
L034  Paul travels 2 miles in one trip.
L035  Paul travels 2 miles in one trip.
L036  Paul travels 2 miles in one trip.
L037  Paul travels 2 miles in one trip.
~~~

## gsm8k-dev-2702

Stephen ordered 2 large pizzas, both cut into 12 slices.  He ate 25% of the pizza.  His friend Pete ate 50% of the remaining pizza.  How many slices are left over?

~~~text
L001  <|question_end|>Answer: Step 1: Calculate the total number of slices in the 2 large pizzas.
L002  2 large pizzas * 12 slices/pizza = 24 slices
L003  Step 2: Calculate the number of slices Stephen ate.
L004  25% of 24 slices = 0.25 * 24 = 6 slices
L005  Step 3: Calculate the number of slices remaining after Stephen ate.
L006  24 slices - 6 slices = 18 slices
L007  Step 4: Calculate the number of slices Pete ate.
L008  50% of 18 slices = 0.50 * 18 = 9 slices
L009  Step 5: Calculate the number of slices left over.
L010  18 slices - 9 slices = 9 slices
L011  Therefore, there are 9 slices of pizza left over.
~~~

## gsm8k-dev-2101

Brenda and nine of her friends want to order a pizza. They decide that each person will eat 2 slices. If each pizza has 4 slices, how many pizzas should they order?

~~~text
L001  Step 1: Calculate the total number of slices needed.
L002  Since each person will eat 2 slices and there are 10 people, the total number of slices needed is 2 slices/person * 10 people = 20 slices.
L003  Step 2: Calculate the number of pizzas needed.
L004  Since each pizza has 4 slices, the number of pizzas needed is 20 slices / 4 slices/pizza = 5 pizzas.
L005  Therefore, they should order 5 pizzas.
~~~

## gsm8k-dev-4493

Janet is getting paid to moderate social media posts. She gets paid 25 cents per post she checks. If it takes her 10 seconds to check a post, how much does she earn per hour?

~~~text
L001  1.
L002  First, we need to find out how many posts Janet can check in an hour.
L003  Since she gets paid 25 cents per post, we can divide 60 minutes by 10 seconds to find out how many posts she can check in an hour.
L004  2. 60 minutes is equal to 3600 seconds.
L005  So, we can divide 3600 seconds by 10 seconds to get 360 posts.
L006  3.
L007  Now, we can multiply the number of posts by the amount Janet gets paid per post. 360 posts x 25 cents = $90.
L008  4.
L009  Therefore, Janet earns $90 per hour.
~~~

## gsm8k-dev-7108

As a child, Bobby was able to jump rope 30 times per minute. Now that he is an adult, he can jump 1 jump per second. How many more jumps than when he was a child is Bobby able to jump now that he is an adult?

~~~text
L001  1.
L002  Bobby was able to jump rope 30 times per minute when he was a child.
L003  2.
L004  Now that he is an adult, he can jump 1 jump per second.
L005  3.
L006  To find the difference, we need to convert the time from minutes to seconds.
L007  4. 30 minutes is equal to 1800 seconds.
L008  5.
L009  So, Bobby was able to jump 1800 times when he was a child.
L010  6.
L011  Now, as an adult, he can jump 1 jump per second.
L012  7.
L013  In one minute, there are 60 seconds.
L014  8.
L015  So, in one minute, Bobby can jump 60 times.
L016  9.
L017  In one hour, there are 60 minutes.
L018  10.
L019  So, in one hour, Bobby can jump 3600 times.
L020  11.
L021  In one day, there are 24 hours.
L022  12.
L023  So, in one day, Bobby can jump 86,400 times.
L024  13.
L025  To find the difference, we subtract the number of jumps when he was a child from the number of jumps as an adult.
L026  14. 86,400 - 1800 = 78,600.
L027  15.
L028  Bobby is able to jump 78,600 more times as an adult than when he was a child.
~~~

## gsm8k-dev-278

The price of a home is $98 per square foot (sq ft).  The house is 2,400 sq ft and the barn out back is 1,000 sq ft.  How much is this property?

~~~text
L001  <|question_end|>Answer: Step 1: Calculate the total square footage of the property by adding the square footage of the house and the barn.
L002  Total square footage = 2,400 sq ft + 1,000 sq ft = 3,400 sq ft
L003  Step 2: Multiply the total square footage by the price per square foot to find the total price of the property.
L004  Total price = 3,400 sq ft * $98/sq ft = $3,232
L005  Therefore, the property is worth $3,232.
~~~

## gsm8k-dev-3347

Barbara has 9 stuffed animals. Trish has two times as many stuffed animals as Barbara. They planned to sell their stuffed animals and donate all the money to their class funds. Barbara will sell her stuffed animals for $2 each while Trish will sell them for $1.50 each. How much money will they donate to their class funds?

~~~text
L001  Step 1: Find the number of stuffed animals Trish has.
L002  Since Trish has two times as many stuffed animals as Barbara, we can multiply the number of Barbara's stuffed animals by 2.
L003  Number of Trish's stuffed animals = 2 * 9 = 18
L004  Step 2: Find the amount of money Barbara will donate.
L005  To find the amount of money Barbara will donate, we need to multiply the number of her stuffed animals by the price she will sell them for.
L006  Amount of money Barbara will donate = 9 * $2 = $18
L007  Step 3: Find the amount of money Trish will donate.
L008  To find the amount of money Trish will donate, we need to multiply the number of her stuffed animals by the price she will sell them for.
L009  Amount of money Trish will donate = 18 * $1.50 = $27
L010  Step 4: Find the total amount of money they will donate.
L011  To find the total amount of money they will donate, we need to add the amount of money Barbara will donate to the amount of money Trish will donate.
L012  Total amount of money they will donate = $18 + $27 = $45
L013  Therefore, they will donate $45 to their class funds.
~~~

## gsm8k-dev-6715

Christine and Janice are having a contest to see who can throw a ball the highest. They each get three throws. On her first throw, Christine throws it 20 feet high. Janice's throw is 4 feet lower than Christine's. On their second throw, Christine throws it ten feet higher than her first throw and Janice throws it twice as high as her first throw. On the final throw, Christine throws it 4 feet higher than her 2nd throw while Janice throws it 17 feet higher than Christine's first throw. What is the height of the highest throw?

~~~text
L001  - Christine's first throw is 20 feet high.
L002  - Janice's first throw is 20 - 4 = 16 feet high.
L003  - On the second throw, Christine throws it 10 feet higher than her first throw, so her second throw is 20 + 10 = 30 feet high.
L004  - Janice throws it twice as high as her first throw, so her second throw is 16 x 2 = 32 feet high.
L005  - On the final throw, Christine throws it 4 feet higher than her second throw, so her third throw is 30 + 4 = 34 feet high.
L006  - Janice throws it 17 feet higher than Christine's first throw, so her third throw is 20 + 17 = 37 feet high.
L007  - Therefore, the height of the highest throw is 37 feet.
~~~

## gsm8k-dev-5165

Gwendolyn can read 200 sentences of a book in 1 hour. She just brought a book from the library, having 20 paragraphs per page. What's the total time Gwendolyn will take to read the book if each paragraph has 10 sentences and the book has 50 pages?

~~~text
L001  Step 1: Calculate the total number of sentences in the book.
L002  Since each page has 20 paragraphs and each paragraph has 10 sentences, the total number of sentences in the book is 20 * 10 = 200 sentences.
L003  Step 2: Calculate the total time Gwendolyn will take to read the book.
L004  Since Gwendolyn can read 200 sentences in 1 hour, she will take 1 hour to read 200 sentences.
L005  Therefore, the total time Gwendolyn will take to read the book is 1 hour.
~~~

## gsm8k-dev-165

Manex is a tour bus driver. He has to drive 55 miles to the destination and drive going back to the starting point on a different way that is 10 miles farther. If he can drive 1 mile for 2 minutes and stayed 2 hours at the destination, how long will it take the bus driver to do the entire tour in hours?

~~~text
L001  Step 1: Calculate the total distance the bus driver has to drive.
L002  55 miles to the destination + 10 miles going back = 65 miles
L003  Step 2: Calculate the total time it takes to drive the distance.
L004  65 miles x 2 minutes per mile = 130 minutes
L005  Step 3: Convert the minutes to hours.
L006  130 minutes ÷ 60 minutes per hour = 2.17 hours
L007  Step 4: Add the time spent at the destination.
L008  2.17 hours + 2 hours = 4.17 hours
L009  Step 5: Round the answer to the nearest hundredth.
L010  4.17 hours ≈ 4.17 hours
L011  Answer: It will take the bus driver approximately 4.17 hours to complete the entire tour.
~~~

## gsm8k-dev-1179

Rob has some baseball cards, and a few are doubles. One third of Rob's cards are doubles, and Jess has 5 times as many doubles as Rob. If Jess has 40 doubles baseball cards, how many baseball cards does Rob have?

~~~text
L001  Let the total number of Rob's baseball cards be x.
L002  Given that one third of Rob's cards are doubles, we can write the equation:
L003  (1/3)x = 40
L004  To solve for x, we can multiply both sides of the equation by 3:
L005  x = 40 * 3
L006  x = 120
L007  Therefore, Rob has 120 baseball cards.
~~~

## gsm8k-dev-5931

Jake's dad can drive the distance from their house to the water park in 30 minutes. He spends half that journey driving 28 miles per hour and the other half driving 60 miles per hour on the highway. If Jake can bike 11 miles per hour, how many hours will it take him to bike to the water park?

~~~text
L001  1.
L002  Jake's dad spends half the journey driving 28 miles per hour, so he covers half the distance in half the time.
L003  2.
L004  This means that the other half of the journey, which is also half the distance, takes twice the time.
L005  3.
L006  So, the total time for the journey is 30 minutes + 30 minutes = 1 hour.
L007  4.
L008  Now, let's find the distance from their house to the water park.
L009  5.
L010  Since Jake's dad covers half the distance in half the time, the total distance is twice the distance covered.
L011  6.
L012  Therefore, the distance from their house to the water park is 2 * 28 miles = 56 miles.
L013  7.
L014  Now, let's find the time it takes for Jake to bike to the water park.
L015  8.
L016  Jake can bike 11 miles per hour, so the time it takes for him to bike 56 miles is 56 miles / 11 miles per hour = 5.18 hours.
L017  9.
L018  However, we need to convert this time to minutes.
L019  10.
L020  There are 60 minutes in an hour, so 5.18 hours is equal to 5.18 * 60 = 308.8 minutes.
L021  11.
L022  Rounding this to the nearest whole number, it takes Jake approximately 309 minutes to bike to the water park.
~~~

## gsm8k-dev-3504

Joe and Adam built a garden wall with three courses of bricks. They realized the wall was too low and added 2 more courses. If each course of the wall had 400 bricks, and they took out half of the bricks in the last course to allow easy checkup of the garden, calculate the total number of bricks the wall has.

~~~text
L001  1.
L002  The wall initially had three courses of bricks, each with 400 bricks, so the total number of bricks is 3 * 400 = 1200 bricks.
L003  2.
L004  They added 2 more courses, so the total number of courses is 3 + 2 = 5 courses.
L005  3.
L006  Each course has 400 bricks, so the total number of bricks in the new courses is 5 * 400 = 2000 bricks.
L007  4.
L008  They took out half of the bricks in the last course, so the total number of bricks in the last course is 400 / 2 = 200 bricks.
L009  5.
L010  The total number of bricks in the wall is the sum of the bricks in the initial courses and the new courses, which is 1200 + 2000 + 200 = 3200 bricks.
L011  Therefore, the wall has a total of 3200 bricks.
~~~

## gsm8k-dev-4903

Margo donated $4300 to Jayden's fundraising campaign. If Julie donated $4700 to Jayden's campaign, What's half the difference in the amount they contributed?

~~~text
L001  Step 1: Find the difference between the amounts donated by Margo and Julie.
L002  $4700 - $4300 = $400
L003  Step 2: Divide the difference by 2 to find half of the difference.
L004  $400 / 2 = $200
L005  Therefore, half the difference in the amount they contributed is $200.
~~~

## gsm8k-dev-2954

A 1000 car parking lot is divided into 3 sections. There are 320 spaces in section 1, and 200 more in section 2 than in section 3. How many spaces are made available in section 2 of the parking lot?

~~~text
L001  1.
L002  We know that there are 320 spaces in section 1.
L003  2.
L004  We also know that there are 200 more spaces in section 2 than in section 3.
L005  3.
L006  Let's assume that there are x spaces in section 3.
L007  4.
L008  This means that there are x + 200 spaces in section 2.
L009  5.
L010  The total number of spaces in the parking lot is 1000, so we can write the equation: 320 + (x + 200) + x = 1000.
L011  6.
L012  Simplifying the equation, we get 2x + 520 = 1000.
L013  7.
L014  Subtracting 520 from both sides, we get 2x = 480.
L015  8.
L016  Dividing both sides by 2, we get x = 240.
L017  9.
L018  Therefore, there are 240 spaces in section 3, and 240 + 200 = 440 spaces in section 2.
~~~

## gsm8k-dev-3049

Andy and Dawn spent the weekend cleaning the house. When putting away the laundry Andy took six minutes more than two times the number of minutes it took Dawn to wash the dishes. If it took Dawn 20 minutes to wash the dishes how many minutes did it take Andy to put away the laundry?

~~~text
L001  <|question_end|>Solution:
L002  Question 1:
L003  Let's assume the number of apples Andy has is A and the number of apples Dawn has is D.
L004  From the given information, we can write two equations:
L005  A = 2D
L006  D = 10
L007  Substituting the value of D in the first equation:
L008  A = 2(10)
L009  A = 20
L010  Therefore, Andy has 20 apples.
L011  Question 2:
L012  Let's assume the number of apples Andy has is A and the number of apples Dawn has is D.
L013  From the given information, we can write two equations:
L014  A = 2D
L015  D = 10
L016  Substituting the value of D in the first equation:
L017  A = 2(10)
L018  A = 20
L019  Therefore, Andy has 20 apples.
L020  Question 3:
L021  Let's assume the number of minutes it took Andy to put away the laundry is A and the number of minutes it took Dawn to wash the dishes is D.
L022  From the given information, we can write two equations:
L023  A = 2D + 6
L024  D = 20
L025  Substituting the value of D in the first equation:
L026  A = 2(20) + 6
L027  A = 40 + 6
L028  A = 46
L029  Therefore, it took Andy 46 minutes to put away the laundry.
L030  <|endofgeneration|>
~~~

## gsm8k-dev-5880

Nedy can eat 8 packs of crackers from Monday to Thursday. If Nedy ate twice the amount on Friday, how many crackers did Nedy eat in all?

~~~text
L001  Step 1: Nedy can eat 8 packs of crackers from Monday to Thursday.
L002  Step 2: On Friday, Nedy ate twice the amount, so we need to double the number of packs from Monday to Thursday.
L003  Step 3: 8 packs x 2 = 16 packs.
L004  Step 4: Nedy ate 16 packs of crackers on Friday.
L005  Step 5: To find the total number of packs Nedy ate in all, we add the packs from Monday to Thursday and the packs from Friday.
L006  Step 6: 8 packs + 16 packs = 24 packs.
L007  Step 7: Nedy ate 24 packs of crackers in all.
~~~

## gsm8k-dev-5013

There are 50 staplers in the stapler.  Stacie staples 3 dozen reports on her desk.  How many staplers are left in the stapler?

~~~text
~~~

