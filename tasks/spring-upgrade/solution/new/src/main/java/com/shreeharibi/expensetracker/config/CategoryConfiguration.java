package com.shreeharibi.expensetracker.config;

import com.shreeharibi.expensetracker.model.Category;
import com.shreeharibi.expensetracker.category.CategoryRepository;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.List;

@Configuration
public class CategoryConfiguration {
    @Bean
    CommandLineRunner commandLineRunnerCategories(
            CategoryRepository categoryRepository) {
        return args -> {

            Category others = new Category(
                    null,
                    "others",
                    "default category"
            );

            Category groceries = new Category(
                    null,
                    "groceries",
                    "You can add groceries here"
            );
            Category travel = new Category(
                    null,
                    "travel",
                    "You can add travel here"
            );
            Category concerts = new Category(
                    null,
                    "concerts",
                    "You can add concerts here"
            );
            Category cinema = new Category(
                    null,
                    "cinema",
                    "You can add cinema here"
            );
            Category fitness = new Category(
                    null,
                    "fitness",
                    "You can add fitness here"
            );

            categoryRepository.saveAll(
                    List.of(
                            others,
                            groceries,
                            travel,
                            concerts,
                            cinema,
                            fitness
                    )
            );
        };
    }
}
