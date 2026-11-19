# GSM8K first-error review

Independent human review. Use the instructions in `../README.md`. Solve each question independently. Do not consult model judgments, checker flags, scorer outputs, or the other reader's labels.

## gsm8k-dev-789

James hurt himself exercising.  The pain subsided after 3 days, but he knew that the injury would take at least 5 times that long to fully heal. After that, he wanted to wait another 3 days before he started working out again.  If he wants to wait 3 weeks after that to start lifting heavy again, how long until he can lift heavy again?

~~~text
L001  1.
L002  James hurt himself exercising.
L003  2.
L004  The pain subsided after 3 days.
L005  3.
L006  The injury will take at least 5 times that long to fully heal.
L007  4.
L008  After that, he wants to wait another 3 days before he starts working out again.
L009  5.
L010  After that, he wants to wait 3 weeks after that to start lifting heavy again.
L011  To find out how long until James can lift heavy again, we need to add up all the time periods:
L012  3 days (pain subsiding) + 5 times 3 days (full healing) + 3 days (waiting to start working out again) + 3 weeks (waiting to start lifting heavy again)
L013  = 3 days + 15 days + 3 days + 21 days
L014  = 45 days
L015  Therefore, it will take James 45 days until he can lift heavy again.
~~~

## gsm8k-dev-5603

James supercharges his car which increases his car's speed by 30%.  He then cuts weight by 15% which increases the speed a further 10 mph.  If his car's original speed was 150 mph what is the new speed?

~~~text
L001  <|question_end|>Solution:
L002  Question 1:
L003  a) The total cost of the tickets is 5 * $10 = $50.
L004  b) The total cost of the tickets is $50.
L005  Question 2:
L006  a) The total cost of the tickets is 5 * $10 = $50.
L007  b) The total cost of the tickets is $50.
L008  Question 3:
L009  a) The total cost of the tickets is 5 * $10 = $50.
L010  b) The total cost of the tickets is $50.
L011  <|endofgeneration|>
~~~

## gsm8k-dev-4175

The vending machine fails to drop a snack when it’s purchased one in six times. One in ten times, it will accidentally drop two snacks. The rest of the time, it drops the purchased snack. If thirty people have used the vending machine once each to purchase a snack, how many snacks has the vending machine dropped?

~~~text
L001  Step 1: The vending machine fails to drop a snack one in six times.
L002  This means that for every six times someone uses the vending machine, it will drop the snack once.
L003  Step 2: One in ten times, the vending machine will accidentally drop two snacks.
L004  This means that for every ten times someone uses the vending machine, it will drop two snacks.
L005  Step 3: The rest of the time, the vending machine drops the purchased snack.
L006  This means that for every ten times someone uses the vending machine, it will drop the purchased snack nine times.
L007  Step 4: If thirty people have used the vending machine once each to purchase a snack, we can calculate the total number of snacks dropped by multiplying the number of times the vending machine is used (30) by the number of times it drops the snack (9) and subtracting the number of times it drops two snacks (3).
L008  30 * 9 - 3 = 267
L009  Therefore, the vending machine has dropped 267 snacks.
~~~

## gsm8k-dev-986

Camden went swimming 16 times in March and Susannah went 24 times. If the number of times they went throughout the month was divided equally among 4 weeks, how many more times a week did Susannah swim than Camden?

~~~text
L001  First, we need to find the total number of times they went swimming in March.
L002  Camden went swimming 16 times and Susannah went swimming 24 times, so the total number of times they went swimming is 16 + 24 = 40 times.
L003  Next, we need to find the number of times they went swimming per week.
L004  Since the number of times they went swimming was divided equally among 4 weeks, we divide 40 by 4 to get 10 times per week.
L005  Now, we can find the difference in the number of times they went swimming per week.
L006  Susannah went swimming 24 times and Camden went swimming 16 times, so the difference is 24 - 16 = 8 times.
L007  Therefore, Susannah went swimming 8 more times per week than Camden.
~~~

## gsm8k-dev-5184

One pair of pants requires 8.5 feet of fabric. Nguyen needs to make 7 pairs of pants for the wedding. He has 3.5 yards of fabric. How many feet of fabric does Nguyen still need for the pants?

~~~text
L001  Step 1: Convert yards to feet.
L002  3.5 yards = 3.5 * 3 = 10.5 feet
L003  Step 2: Calculate the total fabric needed for the pants.
L004  Total fabric needed = 8.5 feet/pair * 7 pairs = 59.5 feet
L005  Step 3: Calculate the fabric still needed.
L006  Fabric still needed = Total fabric needed - Fabric already available
L007  Fabric still needed = 59.5 feet - 10.5 feet = 49 feet
L008  Therefore, Nguyen still needs 49 feet of fabric for the pants.
~~~

## gsm8k-dev-7098

Gertrude the chicken has 10 fleas.  The other chicken, Maud has 5 times the amount of fleas as Olive.  The final chicken, Olive has half the amount of flees as Gertrude.  How many fleas are there?

~~~text
L001  <|question_end|>Tutor: Let's start by assigning a variable to the number of fleas on Olive.
L002  Let's call it "x".
L003  <|question|>Student: Okay, so x is the number of fleas on Olive.
L004  <|question_end|>Tutor: That's right.
L005  Now, we know that Olive has half the amount of fleas as Gertrude.
L006  So, we can write that as x = Gertrude/2.
L007  <|question|>Student: So, x = 10/2, which is 5.
L008  <|question_end|>Tutor: Correct.
L009  Now, we also know that Maud has 5 times the amount of fleas as Olive.
L010  So, we can write that as Maud = 5 * Olive.
L011  <|question|>Student: So, Maud = 5 * 5, which is 25.
L012  <|question_end|>Tutor: Exactly.
L013  Now, we know that Gertrude has 10 fleas.
L014  So, we can write that as Gertrude = 10.
L015  <|question|>Student: So, we can substitute Gertrude = 10 into the equation for Maud, which gives us Maud = 5 * 10, which is 50.
L016  <|question_end|>Tutor: That's right.
L017  Now, we can substitute Maud = 50 into the equation for Olive, which gives us Olive = 50/5, which is 10.
L018  <|question|>Student: So, the total number of fleas is Gertrude + Maud + Olive, which is 10 + 50 + 10, which is 70.
L019  <|question_end|>Tutor: That's correct.
L020  So, there are 70 fleas in total.
~~~

## gsm8k-dev-5292

One afternoon, Rachelle, Gretchen and Rocky threw pennies into the fountain and made wishes.  Rachelle threw 180 pennies into the fountain.  Gretchen threw half as many pennies into the fountain as Rachelle and Rocky threw in one-third as many pennies as Gretchen.  What was the total number of pennies thrown into the fountain by the three of them?

~~~text
L001  Question 2: Rachelle, Gretchen, and Rocky are three friends who decided to throw pennies into a fountain and make wishes.
L002  Rachelle threw 180 pennies into the fountain.
L003  Gretchen threw half as many pennies into the fountain as Rachelle.
L004  Rocky threw in one-third as many pennies as Gretchen.
L005  What is the total number of pennies thrown into the fountain by the three of them?
L006  Answer: Let's break it down step by step.
L007  Question 3: Rachelle, Gretchen, and Rocky are three friends who decided to throw pennies into a fountain and make wishes.
L008  Rachelle threw 180 pennies into the fountain.
L009  Gretchen threw half as many pennies into the fountain as Rachelle.
L010  Rocky threw in one-third as many pennies as Gretchen.
L011  What is the total number of pennies thrown into the fountain by the three of them?
L012  Answer: Let's break it down step by step.
L013  Question 4: Rachelle, Gretchen, and Rocky are three friends who decided to throw pennies into a fountain and make wishes.
L014  Rachelle threw 180 pennies into the fountain.
L015  Gretchen threw half as many pennies into the fountain as Rachelle.
L016  Rocky threw in one-third as many pennies as Gretchen.
L017  What is the total number of pennies thrown into the fountain by the three of them?
L018  Answer: Let's break it down step by step.
L019  Question 5: Rachelle, Gretchen, and Rocky are three friends who decided to throw pennies into a fountain and make wishes.
L020  Rachelle threw 180 pennies into the fountain.
L021  Gretchen threw half as many pennies into the fountain as Rachelle.
L022  Rocky threw in one-third as many pennies as Gretchen.
L023  What is the total number of pennies thrown into the fountain by the three of them?
L024  Answer: Let's
~~~

## gsm8k-dev-2286

Marta works on her grandparent's farm to raise money for a new phone. So far, she has collected $240. For every hour she works, she receives $10. Her grandmother often gives her tips, and she has collected $50 in tips in total. How many hours has Marta worked on the farm so far?

~~~text
L001  1.
L002  Marta has collected $240 so far.
L003  2.
L004  For every hour she works, she receives $10.
L005  3.
L006  Her grandmother has given her $50 in tips.
L007  4.
L008  So, the total amount of money Marta has collected is $240 + $50 = $290.
L009  5.
L010  To find the number of hours Marta has worked, we need to divide the total amount of money she has collected by the amount she earns per hour.
L011  6.
L012  So, $290 ÷ $10 = 29 hours.
L013  7.
L014  Therefore, Marta has worked on the farm for 29 hours so far.
~~~

