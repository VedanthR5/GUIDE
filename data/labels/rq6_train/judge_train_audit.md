# Judge train-label audit (T5, RQ6)

For each draft, read the question and the numbered lines. The judge says the line shown is the first wrong line. Mark `accept` if that line is the first line that is wrong, `reject` if it is not (an earlier line is wrong, or this line is right), or `unsure`. Give a short reason. Fill in `judge_train_audit_responses.csv`. More than 5 rejections out of 20 withdraws the judge-supervised routers from the report.

## gsm8k-train-1635

**Question.** Janet's grades for her first semester of college were 90, 80, 70, and 100. If her semester 2 average was 82 percent, how much higher was her semester 1 average compared to her semester 2 average?

    L001  Step 1: Find the sum of Janet's grades for the first semester.
    L002  90 + 80 + 70 + 100 = 340
    L003  Step 2: Find the sum of Janet's grades for the second semester.
    L004  82 x 4 = 328
    L005  Step 3: Find the difference between the two sums.
    L006  340 - 328 = 12
    L007  Step 4: Divide the difference by the number of grades in the first semester.
    L008  12 / 4 = 3
    L009  Step 5: Subtract the result from the second semester average.
    L010  82 - 3 = 79
    L011  Step 6: The difference between Janet's first semester average and her second semester average is 79 percent.

**Judge's first wrong line:** L004 (misread_question). The question gives the second-semester average, but not the number of grades. Multiplying by 4 does not necessarily give their sum.

## gsm8k-train-239

**Question.** Frank has 7 one-dollar bills, 4 five-dollar bills, 2 ten-dollar bills, and 1 twenty-dollar bill. He goes to buy peanuts, which cost $3 a pound. He buys what he wants and has $4 in change. He plans to eat the peanuts all in one week. How many pounds does he eat on average per day?

    L001  1.
    L002  Frank has a total of $7 + $20 + $40 + $20 = $87.
    L003  2.
    L004  He spends $3 on peanuts, leaving him with $87 - $3 = $84.
    L005  3.
    L006  He has $4 in change, so he must have spent $4 + $84 = $88 on peanuts.
    L007  4.
    L008  Since he plans to eat the peanuts all in one week, he eats $88 / 7 = $12.86 worth of peanuts per day.
    L009  5.
    L010  Since there are 16 ounces in a pound, he eats $12.86 / $3 = 4.29 pounds of peanuts per day.
    L011  6.
    L012  Therefore, he eats an average of 4.29 pounds of peanuts per day.

**Judge's first wrong line:** L002 (arithmetic). Two ten-dollar bills total $20, not $40, so Frank has $67 in all.

## gsm8k-train-2506

**Question.** Tom has only been getting 6 hours of sleep a day.  He increases that by 1/3.  How many hours of sleep does he get per night?

    L001  <|question_end|>Solution:
    L002  Question 1:
    L003  Tom has $100.
    L004  He spends $20 on a video game.
    L005  He spends $30 on a new pair of shoes.
    L006  He spends $10 on a movie ticket.
    L007  He spends $5 on snacks.
    L008  He spends $15 on a gift for his friend.
    L009  He spends $25 on a new book.
    L010  He spends $10 on a toy.
    L011  He spends $5 on a magazine.
    L012  He spends $20 on a concert ticket.
    L013  He spends $10 on a gift card.
    L014  He spends $5 on a snack.
    L015  He spends $15 on a new video game.
    L016  He spends $10 on a movie.
    L017  He spends $5 on a toy.
    L018  He spends $10 on a magazine.
    L019  He spends $5 on a concert ticket.
    L020  He spends $10 on a gift card.
    L021  He spends $5 on a snack.
    L022  He spends $15 on a new video game.
    L023  He spends $10 on a movie.
    L024  He spends $5 on a toy.
    L025  He spends $10 on a magazine.
    L026  He spends $5 on a concert ticket.
    L027  He spends $10 on a gift card.
    L028  He spends $5 on a snack.
    L029  He spends $15 on a new video game.
    L030  He spends $10 on a movie.
    L031  He spends $5 on a toy.
    L032  He spends $10 on a magazine.
    L033  He spends $5 on a concert ticket.
    L034  He spends $10 on a gift card.
    L035  He spends $5 on a snack.
    L036  He spends $15 on a new video game.
    L037  He spends $10 on a movie.
    L038  He spends $5 on a toy.
    L039  He spends $10 on a magazine.
    L040  He spends $5 on a concert ticket.
    L041  He spends $10

**Judge's first wrong line:** L003 (misread_question). The draft introduces an unrelated $100 spending scenario instead of Tom’s sleep. Increasing 6 hours by one-third gives 8 hours.

## gsm8k-train-2575

**Question.** The journey from Abel's house to Alice's house is 35 miles and is divided into 5 equal portions. Abel is driving at a speed of 40 miles per hour. After traveling for 0.7 hours, how many portions of the journey has he covered?

    L001  Step 1: We know that Abel is driving at a speed of 40 miles per hour.
    L002  This means that in one hour, he can cover a distance of 40 miles.
    L003  Step 2: We also know that the journey from Abel's house to Alice's house is 35 miles and is divided into 5 equal portions.
    L004  This means that each portion is 35/5 = 7 miles.
    L005  Step 3: Now, we need to find out how many portions Abel has covered after traveling for 0.7 hours.
    L006  To do this, we can use the formula: distance = speed x time.
    L007  Step 4: In this case, the distance covered is the distance of one portion (7 miles) and the time is 0.7 hours.
    L008  So, we can write the equation as: 7 = 40 x 0.7.
    L009  Step 5: Solving for x, we get x = 7/40 = 0.175.
    L010  This means that after traveling for 0.7 hours, Abel has covered 0.175 portions of the journey.

**Judge's first wrong line:** L007 (wrong_operation). The distance covered in 0.7 hours is 40 × 0.7 = 28 miles, not the 7 miles in one portion. Abel has covered 28 ÷ 7 = 4 portions.

## gsm8k-train-2830

**Question.** Derek finally gets his own allowance. He puts $2 away in January, $4 away in February, $8 away in March, $16 away in April and follows this savings pattern through to December. How much money does he have to spare and save by December?

    L001  In January, Derek saves $2.
    L002  In February, Derek saves $4.
    L003  In March, Derek saves $8.
    L004  In April, Derek saves $16.
    L005  In May, Derek saves $32.
    L006  In June, Derek saves $64.
    L007  In July, Derek saves $128.
    L008  In August, Derek saves $256.
    L009  In September, Derek saves $512.
    L010  In October, Derek saves $1024.
    L011  In November, Derek saves $2048.
    L012  In December, Derek saves $4096.
    L013  To find out how much money Derek has to spare and save by December, we need to add up all the money he saved each month.
    L014  $2 + $4 + $8 + $16 + $32 + $64 + $128 + $256 + $512 + $1024 + $2048 + $4096 = $20,924
    L015  Therefore, Derek has $20,924 to spare and save by December.

**Judge's first wrong line:** L014 (arithmetic). The monthly savings add up to $8,190, not $20,924.

## gsm8k-train-3138

**Question.** Milo's parents tell him that he can win cash rewards for good grades. He will get $5 times the average grade he gets. He gets three 2s, four 3s, a 4, and a 5. How much cash does he get?

    L001  1.
    L002  First, we need to find the average grade.
    L003  To do this, we add up all the grades and divide by the total number of grades.
    L004  In this case, we have (2+2+2+3+3+3+4+5)/8 = 3.125.
    L005  2.
    L006  Now, we multiply the average grade by $5 to find the cash reward.
    L007  In this case, 3.125 x $5 = $15.625.
    L008  3.
    L009  However, since we are dealing with money, we need to round the answer to the nearest cent.
    L010  So, Milo will get $15.63 in cash rewards.

**Judge's first wrong line:** L004 (misread_question). The line omits one of the four grades of 3. The nine grades total 27, so the average is 3 and Milo gets $15.

## gsm8k-train-3344

**Question.** A jar on the family's counter contains change they've been saving a trip to the ice cream shop. There are 123 pennies, 85 nickels, 35 dimes, and a number of quarters. All five family members get a double scoop, which costs $3 each. After the trip, they have 48 cents left over. How many quarters were in the jar?

    L001  1.
    L002  First, we need to find the total amount of money in the jar.
    L003  We can do this by multiplying the number of each coin by its value and adding them together.
    L004  So, 123 pennies would be 123 x $0.01 = $1.23, 85 nickels would be 85 x $0.05 = $4.25, 35 dimes would be 35 x $0.10 = $3.50, and the number of quarters would be x.
    L005  2.
    L006  Next, we need to subtract the cost of the double scoops from the total amount of money in the jar.
    L007  This will give us the remaining amount of money after the trip.
    L008  So, $1.23 + $4.25 + $3.50 + x - ($3 x 5) = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.23 + $4.25 + $3.50 - $15 = $1.

**Judge's first wrong line:** L008 (wrong_operation). The line adds x as a dollar amount even though x is the number of quarters, then drops x entirely. The quarter value should be $0.25x; the correct answer is 26 quarters.

## gsm8k-train-3552

**Question.** There are 60 ridges on a vinyl record. Jerry has 4 cases, each with 3 shelves that can hold 20 records each. If his shelves are 60% full, how many ridges are there on all his records?

    L001  First, we need to find the total number of records Jerry has.
    L002  Since each case has 3 shelves and each shelf can hold 20 records, the total number of records in one case is 3 x 20 = 60 records.
    L003  Since Jerry has 4 cases, the total number of records he has is 4 x 60 = 240 records.
    L004  Next, we need to find the total number of ridges on all his records.
    L005  Since there are 60 ridges on one record, the total number of ridges on all his records is 60 x 240 = 14,400 ridges.
    L006  However, the question states that Jerry's shelves are 60% full.
    L007  This means that only 60% of the shelves are actually holding records.
    L008  To find the number of ridges on all his records, we need to multiply the total number of records by the percentage of shelves that are full.
    L009  This can be written as:
    L010  14,400 x 60% = 8,640 ridges.
    L011  Therefore, there are 8,640 ridges on all of Jerry's records.

**Judge's first wrong line:** L002 (misread_question). A case can hold 60 records, but the line states that it actually contains 60. The shelves are only 60% full overall, so the actual count per case is not established.

## gsm8k-train-3562

**Question.** CJ, KJ, and AJ collect stamps.  CJ has 5 more than twice the number of stamps that KJ has, and KJ has half as many as AJ.  If the three boys have 930 stamps all together, how many stamps does AJ have?

    L001  <|question_end|>Solution:
    L002  Let AJ's number of stamps be x.
    L003  KJ's number of stamps = x/2
    L004  CJ's number of stamps = 2(x/2) + 5 = x + 5
    L005  Total number of stamps = AJ's stamps + KJ's stamps + CJ's stamps
    L006  930 = x + (x/2) + (x + 5)
    L007  930 = 3x + 5
    L008  925 = 3x
    L009  x = 925/3
    L010  x = 305.33
    L011  Since the number of stamps cannot be a decimal, AJ must have 305 stamps.
    L012  AJ has 305 stamps.

**Judge's first wrong line:** L007 (arithmetic). x + x/2 + x equals 2.5x, not 3x. The correct equation gives AJ 370 stamps.

## gsm8k-train-408

**Question.** Three adults whose average weight is 140 pounds went first in the elevator. Two children whose average weight is 64 pounds also went inside. If an elevator sign reads “Maximum weight 600 pounds.", what is the maximum weight of the next person to get in the elevator so that it will not be overloaded?

    L001  1.
    L002  The three adults weigh 140 pounds each, so their total weight is 420 pounds.
    L003  2.
    L004  The two children weigh 64 pounds each, so their total weight is 128 pounds.
    L005  3.
    L006  The total weight of the first group is 420 + 128 = 548 pounds.
    L007  4.
    L008  The maximum weight the elevator can hold is 600 pounds.
    L009  5.
    L010  To find the maximum weight of the next person, we subtract the total weight of the first group from the maximum weight the elevator can hold.
    L011  6. 600 - 548 = 52 pounds.
    L012  7.
    L013  Therefore, the maximum weight of the next person to get in the elevator is 52 pounds.

**Judge's first wrong line:** L002 (misread_question). An average of 140 pounds does not mean each adult weighs 140 pounds, although their total is correctly calculated as 420 pounds.

## gsm8k-train-4293

**Question.** At a CD store, 40% of the CDs cost $10 each, and the rest cost $5 each. Prince bought half the CDs sold at $10 each, and all of the CDs sold at $5 each. If the total number of CDs was 200, how much money did Prince spend on buying the CDs?

    L001  Step 1: Calculate the number of CDs sold at $10 each:
    L002  Number of CDs sold at $10 each = 40% of 200 = 0.4 * 200 = 80 CDs
    L003  Step 2: Calculate the number of CDs sold at $5 each:
    L004  Number of CDs sold at $5 each = Total number of CDs - Number of CDs sold at $10 each = 200 - 80 = 120 CDs
    L005  Step 3: Calculate the total cost of CDs bought by Prince:
    L006  Total cost of CDs bought by Prince = (Number of CDs bought at $10 each * Cost per CD) + (Number of CDs bought at $5 each * Cost per CD)
    L007  Total cost of CDs bought by Prince = (80 CDs * $10) + (120 CDs * $5) = $800 + $600 = $1400
    L008  Therefore, Prince spent $1400 on buying the CDs.

**Judge's first wrong line:** L007 (misread_question). Prince bought only half of the 80 CDs priced at $10, not all 80. He spent 40 × $10 + 120 × $5 = $1,000.

## gsm8k-train-4710

**Question.** The distance between Arizona and New York is around 2,000 miles by plane. The distance between the 2 different US states increases by 40% if someone decides to drive instead of flying. Missouri is midway between Arizona and New York. How far away is Missouri from New York if someone decides to go by car?

    L001  1.
    L002  The distance between Arizona and New York is 2,000 miles.
    L003  2.
    L004  If someone decides to drive instead of fly, the distance increases by 40%.
    L005  3.
    L006  This means the new distance is 2,000 x 1.4 = 2,800 miles.
    L007  4.
    L008  Missouri is midway between Arizona and New York, so it is halfway between 2,000 miles and 2,800 miles.
    L009  5.
    L010  To find the distance from Missouri to New York, we need to divide the total distance by 2.
    L011  6. 2,800 miles / 2 = 1,400 miles.
    L012  7.
    L013  Therefore, Missouri is 1,400 miles away from New York if someone decides to go by car.

**Judge's first wrong line:** L008 (wrong_operation). Missouri is halfway along the route, not halfway between the flight and driving distances. The later calculation of 2,800 ÷ 2 = 1,400 miles is correct.

## gsm8k-train-5568

**Question.** Mary wants 144 cupcakes for her party. Mary has already made 36 cherry cupcakes, and 48 berry cupcakes. Mary wants to make an even number of chocolate and vanilla cupcakes for the rest. How much of each should she make?

    L001  1.
    L002  Mary has already made 36 cherry cupcakes and 48 berry cupcakes, so she has made a total of 84 cupcakes.
    L003  2.
    L004  Mary wants to make an even number of chocolate and vanilla cupcakes, so she needs to make the same number of each.
    L005  3.
    L006  Let's call the number of chocolate cupcakes x and the number of vanilla cupcakes x.
    L007  4.
    L008  Mary wants to make a total of 144 cupcakes, so we can write the equation: x + x = 144.
    L009  5.
    L010  Simplifying the equation, we get 2x = 144.
    L011  6.
    L012  Dividing both sides of the equation by 2, we get x = 72.
    L013  7.
    L014  Mary needs to make 72 chocolate cupcakes and 72 vanilla cupcakes.

**Judge's first wrong line:** L008 (wrong_operation). The equation ignores the 84 cupcakes already made. It should be x + x = 144 - 84 = 60, so Mary needs 30 of each.

## gsm8k-train-563

**Question.** There are 84 people waiting in line to ride a roller coaster at an amusement park.  The roller coaster has 7 cars, and each car seats 2 people.  How many times will the ride operator have to run the roller coaster to give everyone in line a turn?

    L001  1.
    L002  First, we need to find out how many people can ride the roller coaster at once.
    L003  Since each car seats 2 people, we can divide the total number of people (84) by 2 to get the maximum number of people that can ride at once. 84 ÷ 2 = 42.
    L004  2.
    L005  Next, we need to find out how many times the ride operator needs to run the roller coaster to give everyone in line a turn.
    L006  Since there are 7 cars and each car can hold 2 people, we can multiply the number of cars (7) by the number of people that can ride at once (42) to get the total number of people that can ride at once. 7 x 42 = 294.
    L007  3.
    L008  Finally, we can divide the total number of people in line (84) by the total number of people that can ride at once (294) to find out how many times the ride operator needs to run the roller coaster. 84 ÷ 294 = 0.28.
    L009  4.
    L010  Since we can't have a fraction of a ride, we need to round up to the nearest whole number.
    L011  This means that the ride operator needs to run the roller coaster at least 1 time to give everyone in line a turn.
    L012  5.
    L013  However, we also need to consider that the ride operator may need to make multiple runs to accommodate all 84 people in line.
    L014  This means that the ride operator may need to run the roller coaster more than once to give everyone in line a turn.
    L015  6.
    L016  To find out how many times the ride operator needs to run the roller coaster, we can divide the total number of people in line (84) by the number of people that can ride at once (294) and round up to the nearest whole number. 84 ÷ 294 = 0.28.
    L017  Rounded up, this means that the ride operator needs to

**Judge's first wrong line:** L003 (wrong_operation). Dividing 84 by 2 does not give the capacity per ride. The 7 cars seat 7 × 2 = 14 people per ride, so 84 ÷ 14 = 6 rides are needed.

## gsm8k-train-6040

**Question.** Jack and Rose want to start a dog-walking business after school. They made 1,236 flyers to hand out around their neighborhood. Jack handed 120 flyers while Rose handed 320 flyers. How many flyers are left to be handed out around?

    L001  1.
    L002  First, we need to find the total number of flyers handed out by Jack and Rose.
    L003  Jack handed 120 flyers and Rose handed 320 flyers, so the total is 120 + 320 = 440 flyers.
    L004  2.
    L005  Next, we need to subtract the total number of flyers handed out from the total number of flyers made. 1,236 flyers were made and 440 flyers were handed out, so the remaining flyers are 1,236 - 440 = 876 flyers.
    L006  3.
    L007  Therefore, there are 876 flyers left to be handed out around.

**Judge's first wrong line:** L005 (arithmetic). The subtraction is appropriate, but 1,236 - 440 = 796, not 876.

## gsm8k-train-6050

**Question.** Haleigh needs to buy leggings for her pet animals. She has 4 dogs and 3 cats. How many pairs of leggings does she need?

    L001  Step 1: We know that Haleigh has 4 dogs and 3 cats.
    L002  Step 2: Since each animal needs a pair of leggings, we can add the number of dogs and cats together.
    L003  Step 3: 4 + 3 = 7.
    L004  Step 4: Therefore, Haleigh needs 7 pairs of leggings for her pet animals.

**Judge's first wrong line:** L002 (wrong_operation). Each dog and cat has four legs, so each needs two pairs of leggings. The seven animals need 14 pairs.

## gsm8k-train-6253

**Question.** Dan can get to the center of a lollipop in 58 licks.  Micheal does it in 63 licks.  Sam & David each take 70 licks to get to the center of a lollipop while Lance only needs 39 licks.  What is the average amount of licks it takes to get to the center of a lollipop?

    L001  To find the average amount of licks it takes to get to the center of a lollipop, we need to add up the number of licks it takes for each person and divide it by the total number of people.
    L002  Dan takes 58 licks, Michael takes 63 licks, Sam takes 70 licks, and David takes 70 licks.
    L003  To find the total number of licks, we add up the number of licks for each person: 58 + 63 + 70 + 70 = 281.
    L004  Since there are 4 people, we divide the total number of licks by 4: 281 ÷ 4 = 70.25.
    L005  Therefore, the average amount of licks it takes to get to the center of a lollipop is 70.25.

**Judge's first wrong line:** L003 (misread_question). The total omits Lance's 39 licks. All five people total 300 licks, giving an average of 60.

## gsm8k-train-6587

**Question.** A school has 100 students. Half of the students are girls, the other half are boys.  20% of the girls have dogs at home and 10% of the boys have dogs at home.  How many students own dogs?

    L001  <|question_end|>Solution:
    L002  Question 1:
    L003  Total number of students = 100
    L004  Number of girls = 100/2 = 50
    L005  Number of boys = 100/2 = 50
    L006  Number of students who own dogs = (50/100) * 20 = 10
    L007  Question 2:
    L008  Total number of students = 100
    L009  Number of girls = 100/2 = 50
    L010  Number of boys = 100/2 = 50
    L011  Number of students who own dogs = (50/100) * 20 = 10
    L012  Number of students who do not own dogs = 100 - 10 = 90
    L013  Question 3:
    L014  Total number of students = 100
    L015  Number of girls = 100/2 = 50
    L016  Number of boys = 100/2 = 50
    L017  Number of girls who own dogs = (50/100) * 20 = 10
    L018  Number of boys who own dogs = (50/100) * 10 = 5
    L019  Number of students who own dogs = 10 + 5 = 15
    L020  <|endofgeneration|>

**Judge's first wrong line:** L006 (wrong_operation). The calculation counts only the 10 girls who own dogs, not all students. Another 5 boys own dogs, for a total of 15 students.

## gsm8k-train-7110

**Question.** Jack and Jill went up the hill to fetch water to fill a 600 gallon tank. Each bucket is five gallons. Jack is stronger, and is able to carry two buckets of water at a time, but Jill can only manage one. Also, Jack can complete three trips to the well and back in the time it takes Jill to make two trips. How many trips will Jill make before the tank is filled?

    L001  1.
    L002  First, we need to determine how many trips Jack can make in the time it takes Jill to make two trips.
    L003  Since Jack can complete three trips in the time it takes Jill to make two trips, we can say that Jack is three times as fast as Jill.
    L004  2.
    L005  Next, we need to determine how many trips Jack can make in total.
    L006  Since each trip is two buckets of water, and Jack can carry two buckets at a time, he can make a total of four trips in the time it takes Jill to make two trips.
    L007  3.
    L008  Now, we need to determine how many trips Jill can make in total.
    L009  Since each trip is one bucket of water, and Jill can only carry one bucket at a time, she can make a total of two trips in the time it takes Jack to make four trips.
    L010  4.
    L011  Finally, we need to determine how many trips Jill needs to make in order to fill the 600 gallon tank.
    L012  Since each trip is one bucket of water, and Jill can only carry one bucket at a time, she will need to make 600 trips in order to fill the tank.
    L013  5.
    L014  Therefore, Jill will make 600 trips before the tank is filled.

**Judge's first wrong line:** L003 (wrong_operation). Jack makes 3 trips in the time Jill makes 2, so his trip rate is 3/2 times Jill’s, not 3 times.

## gsm8k-train-7282

**Question.** Oliver has $40 and 200 quarters. If he gives his sister $5 and 120 quarters, how much money in total is he left with?

    L001  1.
    L002  Oliver has $40.
    L003  2.
    L004  Oliver gives his sister $5, so he is left with $40 - $5 = $35.
    L005  3.
    L006  Oliver also gives his sister 120 quarters, which is equivalent to 120 * $0.25 = $30.
    L007  4.
    L008  Oliver is now left with $35 - $30 = $5.
    L009  Therefore, Oliver is left with $5.

**Judge's first wrong line:** L008 (wrong_operation). The $30 in quarters should be subtracted from the value of Oliver's 200 quarters, not from his remaining $35. He has $35 plus 80 quarters ($20), for a total of $55.

