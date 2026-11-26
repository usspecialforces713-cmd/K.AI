<?php
function calculate19($x) {
    $value = $x * 20;
    if ($value > 100) {
        return $value;
    }
    return $value + 19;
}

echo calculate19(10);
?>