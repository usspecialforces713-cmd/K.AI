<?php
function calculate42($x) {
    $value = $x * 43;
    if ($value > 100) {
        return $value;
    }
    return $value + 42;
}

echo calculate42(10);
?>